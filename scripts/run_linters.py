#!/usr/bin/env python3
"""Run ROS 2 linters directly on source packages without requiring colcon build."""

import os
import subprocess
import sys
import xml.etree.ElementTree as ET

PYTHON_BUILD_TYPES = ('ros.ament_python', 'ament_python', 'python')
PYTHON_LINT_MAP = (
    ('test_flake8', 'flake8'),
    ('test_pep257', 'pep257'),
    ('test_copyright', 'copyright'),
)
CPP_EXTENSIONS = ('.c', '.cc', '.cpp', '.cxx', '.h', '.hh', '.hpp', '.hxx')
SKIP_DIRS = {'build', 'install', 'log', '__pycache__', '.git', '.venv', 'venv'}


def parse_skip_linters(raw: str) -> set[str]:
    """Parse space- or newline-separated linter names, normalizing optional ament_ prefix."""
    skipped: set[str] = set()
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        for token in line.split():
            norm = token.strip().lower()
            if norm.startswith('ament_'):
                norm = norm[len('ament_'):]
            if norm:
                skipped.add(norm)
    return skipped


def parse_package_xml(pkg_xml_path: str) -> tuple[str, str]:
    root = ET.parse(pkg_xml_path).getroot()
    name_el = root.find('name')
    pkg_name = name_el.text.strip() if name_el is not None and name_el.text else os.path.basename(
        os.path.dirname(pkg_xml_path)
    )
    build_type = ''
    export_el = root.find('export')
    if export_el is not None:
        bt_el = export_el.find('build_type')
        if bt_el is not None and bt_el.text:
            build_type = bt_el.text.strip()
    if not build_type:
        pkg_dir = os.path.dirname(pkg_xml_path)
        if os.path.isfile(os.path.join(pkg_dir, 'CMakeLists.txt')):
            build_type = 'ament_cmake'
        elif os.path.isfile(os.path.join(pkg_dir, 'setup.py')):
            build_type = 'ament_python'
    return pkg_name, build_type


def discover_source_packages(root_path: str) -> tuple[dict[str, str], dict[str, str]]:
    cmake_pkgs: dict[str, str] = {}
    python_pkgs: dict[str, str] = {}

    for dirpath, dirnames, filenames in os.walk(root_path):
        if 'COLCON_IGNORE' in filenames:
            dirnames[:] = []
            continue
        dirnames[:] = [
            d for d in sorted(dirnames)
            if not d.startswith('.') and d not in SKIP_DIRS
        ]
        if 'package.xml' in filenames:
            pkg_name, build_type = parse_package_xml(os.path.join(dirpath, 'package.xml'))
            if build_type in PYTHON_BUILD_TYPES:
                python_pkgs[pkg_name] = dirpath
            else:
                cmake_pkgs[pkg_name] = dirpath
            dirnames[:] = []

    return cmake_pkgs, python_pkgs


def has_cpp_sources(pkg_abs: str) -> bool:
    for dirpath, dirnames, filenames in os.walk(pkg_abs):
        dirnames[:] = [
            d for d in sorted(dirnames)
            if not d.startswith('.') and d not in SKIP_DIRS
        ]
        for fname in filenames:
            if fname.endswith(CPP_EXTENSIONS):
                return True
    return False


def find_python_lint_files(pkg_abs: str) -> list[tuple[str, str]]:
    """Find ament lint test files paired with their canonical linter name."""
    lint_files: list[tuple[str, str]] = []
    for dirpath, dirnames, filenames in os.walk(pkg_abs):
        dirnames[:] = [
            d for d in sorted(dirnames)
            if not d.startswith('.') and d not in SKIP_DIRS
        ]
        for fname in sorted(filenames):
            if not fname.endswith('.py'):
                continue
            for tok, linter_name in PYTHON_LINT_MAP:
                if tok in fname:
                    rel = os.path.relpath(os.path.join(dirpath, fname), pkg_abs)
                    lint_files.append((rel, linter_name))
                    break
    return lint_files


def run_ament_cmd(
    pkg: str,
    linter: str,
    cmd: list[str],
    lint_issues: list[str],
) -> None:
    print(f"Running {linter} for '{pkg}': {' '.join(cmd)}", flush=True)
    rc = subprocess.run(cmd).returncode
    if rc != 0:
        lint_issues.append(f'{pkg}({linter} rc={rc})')


def main() -> int:
    target_dir = os.environ['TARGET_DIR']
    lint_strict = os.environ.get('INPUT_LINT_STRICT', 'true').lower() == 'true'
    skip_linters = parse_skip_linters(os.environ.get('INPUT_SKIP_LINTERS', ''))
    level = 'error' if lint_strict else 'warning'

    ws_abs = os.getcwd()
    target_root = os.path.join(ws_abs, 'src', target_dir)
    results_dir = os.path.join(ws_abs, 'test_results_lint')
    os.makedirs(results_dir, exist_ok=True)

    cmake_pkgs, python_pkgs = discover_source_packages(target_root)
    print(f"Discovered source packages for linting under src/{target_dir}:")
    print(f"  CMake/other ({len(cmake_pkgs)}): {' '.join(cmake_pkgs.keys()) or '<none>'}")
    print(f"  Python ({len(python_pkgs)}): {' '.join(python_pkgs.keys()) or '<none>'}")
    if skip_linters:
        print(f"  Skipped linters: {' '.join(sorted(skip_linters))}")

    if not cmake_pkgs and not python_pkgs:
        print('No ROS 2 packages found; skipping linters.')
        return 0

    lint_issues: list[str] = []

    for pkg, pkg_abs in cmake_pkgs.items():
        xml_dir = os.path.join(results_dir, 'cmake', pkg)
        os.makedirs(xml_dir, exist_ok=True)

        if 'lint_cmake' not in skip_linters and os.path.isfile(os.path.join(pkg_abs, 'CMakeLists.txt')):
            run_ament_cmd(
                pkg,
                'ament_lint_cmake',
                ['ament_lint_cmake', '--xunit-file', os.path.join(xml_dir, 'lint_cmake.xunit.xml'), pkg_abs],
                lint_issues,
            )

        if 'xmllint' not in skip_linters:
            run_ament_cmd(
                pkg,
                'ament_xmllint',
                ['ament_xmllint', '--xunit-file', os.path.join(xml_dir, 'xmllint.xunit.xml'), pkg_abs],
                lint_issues,
            )

        if has_cpp_sources(pkg_abs):
            if 'cpplint' not in skip_linters:
                run_ament_cmd(
                    pkg,
                    'ament_cpplint',
                    ['ament_cpplint', '--xunit-file', os.path.join(xml_dir, 'cpplint.xunit.xml'), pkg_abs],
                    lint_issues,
                )
            if 'uncrustify' not in skip_linters:
                run_ament_cmd(
                    pkg,
                    'ament_uncrustify',
                    ['ament_uncrustify', '--xunit-file', os.path.join(xml_dir, 'uncrustify.xunit.xml'), pkg_abs],
                    lint_issues,
                )

    for pkg, pkg_abs in python_pkgs.items():
        xml_dir = os.path.join(results_dir, 'python', pkg)
        os.makedirs(xml_dir, exist_ok=True)

        if 'xmllint' not in skip_linters:
            run_ament_cmd(
                pkg,
                'ament_xmllint',
                ['ament_xmllint', '--xunit-file', os.path.join(xml_dir, 'xmllint.xunit.xml'), pkg_abs],
                lint_issues,
            )

        discovered_files = find_python_lint_files(pkg_abs)
        if discovered_files:
            selected_files = [
                rel for rel, linter_name in discovered_files
                if linter_name not in skip_linters
            ]
            if not selected_files:
                print(f"All pytest lint files for '{pkg}' are skipped via skip_linters.", flush=True)
                continue

            xml_path = os.path.join(xml_dir, 'pytest.xml')
            cmd = [
                sys.executable, '-m', 'pytest', '-v',
                *selected_files,
                f'--junitxml={xml_path}',
            ]
            print(
                f"Running lint pytest for '{pkg}' in {os.path.relpath(pkg_abs, ws_abs)}: {' '.join(cmd)}",
                flush=True,
            )
            rc = subprocess.run(cmd, cwd=pkg_abs).returncode
            if rc == 0:
                print(f"Package '{pkg}' lint pytest passed.", flush=True)
            elif rc == 5:
                print(f"Package '{pkg}' collected 0 lint tests (pytest exit code 5); skipping.", flush=True)
            else:
                lint_issues.append(f'{pkg}(pytest rc={rc})')
        else:
            print(
                f"Package '{pkg}' has no pytest lint test files; running ament_flake8 / ament_pep257 directly.",
                flush=True,
            )
            if 'flake8' not in skip_linters:
                run_ament_cmd(
                    pkg,
                    'ament_flake8',
                    ['ament_flake8', '--xunit-file', os.path.join(xml_dir, 'flake8.xunit.xml'), pkg_abs],
                    lint_issues,
                )
            if 'pep257' not in skip_linters:
                run_ament_cmd(
                    pkg,
                    'ament_pep257',
                    ['ament_pep257', '--xunit-file', os.path.join(xml_dir, 'pep257.xunit.xml'), pkg_abs],
                    lint_issues,
                )

    if lint_issues:
        print(f"::{level}::Lint checks reported issues: {', '.join(lint_issues)}")
        return 1

    print('All lint checks passed.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
