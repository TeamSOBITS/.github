#!/usr/bin/env python3
"""Discover built target packages and run CMake / Python unit tests (excluding linters)."""

import os
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

LINTER_CTEST_REGEX = (
    '(flake8|pep257|copyright|lint_cmake|cpplint|uncrustify|xmllint|cppcheck)'
)
PYTHON_BUILD_TYPES = ('ros.ament_python', 'ament_python', 'python')


def discover_packages(target_dir: str) -> tuple[list[str], dict[str, str]]:
    proc = subprocess.run(
        ['colcon', 'list', '--base-paths', f'src/{target_dir}'],
        capture_output=True,
        text=True,
        check=True,
    )
    cmake_pkgs: list[str] = []
    python_pkgs: dict[str, str] = {}

    for raw in proc.stdout.splitlines():
        line = raw.strip()
        if not line:
            continue
        parts = line.split('\t')
        if len(parts) < 3:
            continue
        pkg_name = parts[0].strip()
        pkg_path = parts[1].strip()
        pkg_type = parts[2].strip().strip('()')
        if not pkg_name or not os.path.isdir(os.path.join('build', pkg_name)):
            continue
        if pkg_type in PYTHON_BUILD_TYPES:
            python_pkgs[pkg_name] = pkg_path
        else:
            cmake_pkgs.append(pkg_name)

    return cmake_pkgs, python_pkgs


def copy_cmake_xmls(dst_root: str) -> None:
    for root_dir, _, files in os.walk('build'):
        for fname in files:
            is_test_xml = fname.endswith('.xml') and (
                '/test_results/' in root_dir.replace('\\', '/')
                or root_dir.endswith('/test_results')
                or fname == 'pytest.xml'
            )
            if not is_test_xml:
                continue
            src = os.path.join(root_dir, fname)
            dst = os.path.join(dst_root, src)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(src, dst)


def parse_cmake_package_rcs() -> dict[str, int]:
    events_log = os.path.join('log', 'latest_test', 'events.log')
    pkg_rcs: dict[str, int] = {}
    if not os.path.isfile(events_log):
        return pkg_rcs
    pattern = re.compile(r"\(([^)]+)\)\s+CommandEnded:\s+\{.*'returncode':\s*(-?\d+)")
    with open(events_log, encoding='utf-8', errors='replace') as fh:
        for line in fh:
            m = pattern.search(line)
            if m:
                pkg_rcs[m.group(1)] = int(m.group(2))
    return pkg_rcs


def main() -> int:
    target_dir = os.environ['TARGET_DIR']
    require_tests = os.environ.get('INPUT_REQUIRE_TESTS', 'false').lower() == 'true'

    cmake_pkgs, python_pkgs = discover_packages(target_dir)
    all_pkgs = cmake_pkgs + list(python_pkgs.keys())
    print(f"Target repository built packages ({len(all_pkgs)}): {' '.join(all_pkgs) or '<none>'}")
    print(f"  CMake/other ({len(cmake_pkgs)}): {' '.join(cmake_pkgs) or '<none>'}")
    print(f"  Python ({len(python_pkgs)}): {' '.join(python_pkgs.keys()) or '<none>'}")

    if not all_pkgs:
        if require_tests:
            print('::error::require_tests is true, but 0 target packages were built.')
            return 1
        print('No built target packages found; skipping unit tests.')
        return 0

    ws_abs = os.getcwd()
    results_dir = os.path.join(ws_abs, 'test_results_unit')
    os.makedirs(results_dir, exist_ok=True)

    cmake_test_rc = 0
    cmake_result_rc = 0
    if cmake_pkgs:
        cmake_test_rc = subprocess.run(
            [
                'colcon', 'test',
                '--packages-select', *cmake_pkgs,
                '--event-handlers', 'console_direct+',
                '--ctest-args', ' -E', LINTER_CTEST_REGEX,
            ]
        ).returncode
        cmake_result_rc = subprocess.run(
            ['colcon', 'test-result', '--test-result-base', 'build', '--verbose']
        ).returncode
        copy_cmake_xmls(results_dir)

    python_bad_pkgs: list[str] = []
    for pkg, rel_path in python_pkgs.items():
        pkg_abs = os.path.join(ws_abs, rel_path)
        xml_dir = os.path.join(results_dir, 'python', pkg)
        os.makedirs(xml_dir, exist_ok=True)
        xml_path = os.path.join(xml_dir, 'pytest.xml')

        cmd = [
            sys.executable, '-m', 'pytest', '-v',
            '--ignore-glob=*test_flake8*',
            '--ignore-glob=*test_pep257*',
            '--ignore-glob=*test_copyright*',
            '--ignore-glob=**/*test_flake8*',
            '--ignore-glob=**/*test_pep257*',
            '--ignore-glob=**/*test_copyright*',
            '-k', 'not (flake8 or pep257 or copyright)',
            f'--junitxml={xml_path}',
        ]
        print(f"Running unit pytest for '{pkg}' in {rel_path}: {' '.join(cmd)}", flush=True)
        proc = subprocess.run(cmd, cwd=pkg_abs)
        if proc.returncode == 0:
            print(f"Package '{pkg}' unit pytest passed.", flush=True)
        elif proc.returncode == 5:
            print(
                f"Package '{pkg}' collected 0 unit tests (pytest exit code 5); treating as 0-test pass.",
                flush=True,
            )
        else:
            python_bad_pkgs.append(f'{pkg}(pytest rc={proc.returncode})')

    total_tests = total_skipped = total_failures = total_errors = 0
    for root_dir, _, files in os.walk(results_dir):
        for fname in files:
            if not fname.endswith('.xml'):
                continue
            fpath = os.path.join(root_dir, fname)
            try:
                root = ET.parse(fpath).getroot()
            except Exception as exc:
                print(f'::error::Failed to parse test result XML {fpath}: {exc}')
                return 1
            suites = [root] if root.tag == 'testsuite' else list(root.findall('.//testsuite'))
            for suite in suites:
                total_tests += int(suite.attrib.get('tests', 0))
                total_skipped += int(suite.attrib.get('skipped', 0))
                total_failures += int(suite.attrib.get('failures', 0))
                total_errors += int(suite.attrib.get('errors', 0))

    executed_tests = max(0, total_tests - total_skipped)
    print(
        f'Unit test summary: tests={total_tests}, executed={executed_tests}, '
        f'skipped={total_skipped}, failures={total_failures}, errors={total_errors}, '
        f'cmake_colcon_rc={cmake_test_rc}, cmake_result_rc={cmake_result_rc}'
    )

    if total_failures > 0 or total_errors > 0 or cmake_result_rc != 0:
        print('::error::Unit tests failed.')
        return 1

    if python_bad_pkgs:
        print(f"::error::Python unit tests failed: {', '.join(python_bad_pkgs)}")
        return 1

    if cmake_pkgs and cmake_test_rc != 0:
        pkg_rcs = parse_cmake_package_rcs()
        bad_pkgs = [f"{p}(rc={pkg_rcs.get(p, 'unknown')})" for p in cmake_pkgs if pkg_rcs.get(p) != 0]
        if bad_pkgs:
            print(
                f"::error::colcon test exited with code {cmake_test_rc}; "
                f"non-zero packages: {', '.join(bad_pkgs)}"
            )
            return 1

    if require_tests and executed_tests == 0:
        print('::error::require_tests is true, but 0 unit tests were executed.')
        return 1

    if executed_tests == 0:
        print('No unit tests executed in target repository; continuing because require_tests is false.')

    return 0


if __name__ == '__main__':
    sys.exit(main())
