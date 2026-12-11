#!/usr/bin/env python3
"""Run ROS 2 linters directly on source packages without requiring colcon build."""

import os
import subprocess
import sys
import xml.etree.ElementTree as ET

PYTHON_BUILD_TYPES = ('ros.ament_python', 'ament_python', 'python')
PYTHON_LINT_TOKENS = ('test_flake8', 'test_pep257', 'test_copyright')
SKIP_DIRS = {'build', 'install', 'log', '__pycache__', '.git', '.venv', 'venv'}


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


def find_python_lint_files(pkg_abs: str) -> list[str]:
    """Find only ament lint test files so pytest does not import heavy unit test deps."""
    lint_files: list[str] = []
    for dirpath, dirnames, filenames in os.walk(pkg_abs):
        dirnames[:] = [
            d for d in sorted(dirnames)
            if not d.startswith('.') and d not in SKIP_DIRS
        ]
        for fname in sorted(filenames):
            if fname.endswith('.py') and any(tok in fname for tok in PYTHON_LINT_TOKENS):
                lint_files.append(os.path.relpath(os.path.join(dirpath, fname), pkg_abs))
    return lint_files


def main() -> int:
    target_dir = os.environ['TARGET_DIR']
    lint_strict = os.environ.get('INPUT_LINT_STRICT', 'true').lower() == 'true'
    level = 'error' if lint_strict else 'warning'

    ws_abs = os.getcwd()
    target_root = os.path.join(ws_abs, 'src', target_dir)
    results_dir = os.path.join(ws_abs, 'test_results_lint')
    os.makedirs(results_dir, exist_ok=True)

    cmake_pkgs, python_pkgs = discover_source_packages(target_root)
    print(f"Discovered source packages for linting under src/{target_dir}:")
    print(f"  CMake/other ({len(cmake_pkgs)}): {' '.join(cmake_pkgs.keys()) or '<none>'}")
    print(f"  Python ({len(python_pkgs)}): {' '.join(python_pkgs.keys()) or '<none>'}")

    if not cmake_pkgs and not python_pkgs:
        print('No ROS 2 packages found; skipping linters.')
        return 0

    lint_issues: list[str] = []

    for pkg, pkg_abs in cmake_pkgs.items():
        xml_dir = os.path.join(results_dir, 'cmake', pkg)
        os.makedirs(xml_dir, exist_ok=True)

        if os.path.isfile(os.path.join(pkg_abs, 'CMakeLists.txt')):
            cmake_xml = os.path.join(xml_dir, 'lint_cmake.xunit.xml')
            cmd = ['ament_lint_cmake', '--xunit-file', cmake_xml, pkg_abs]
            print(f"Running ament_lint_cmake for '{pkg}': {' '.join(cmd)}", flush=True)
            rc = subprocess.run(cmd).returncode
            if rc != 0:
                lint_issues.append(f'{pkg}(ament_lint_cmake rc={rc})')

        xml_out = os.path.join(xml_dir, 'xmllint.xunit.xml')
        cmd = ['ament_xmllint', '--xunit-file', xml_out, pkg_abs]
        print(f"Running ament_xmllint for '{pkg}': {' '.join(cmd)}", flush=True)
        rc = subprocess.run(cmd).returncode
        if rc != 0:
            lint_issues.append(f'{pkg}(ament_xmllint rc={rc})')

    for pkg, pkg_abs in python_pkgs.items():
        lint_files = find_python_lint_files(pkg_abs)
        if not lint_files:
            print(f"Package '{pkg}' has no pytest lint files; skipping.", flush=True)
            continue

        xml_dir = os.path.join(results_dir, 'python', pkg)
        os.makedirs(xml_dir, exist_ok=True)
        xml_path = os.path.join(xml_dir, 'pytest.xml')

        cmd = [
            sys.executable, '-m', 'pytest', '-v',
            *lint_files,
            f'--junitxml={xml_path}',
        ]
        print(f"Running lint pytest for '{pkg}' in {os.path.relpath(pkg_abs, ws_abs)}: {' '.join(cmd)}", flush=True)
        rc = subprocess.run(cmd, cwd=pkg_abs).returncode
        if rc == 0:
            print(f"Package '{pkg}' lint pytest passed.", flush=True)
        elif rc == 5:
            print(f"Package '{pkg}' collected 0 lint tests (pytest exit code 5); skipping.", flush=True)
        else:
            lint_issues.append(f'{pkg}(pytest rc={rc})')

    if lint_issues:
        print(f"::{level}::Lint checks reported issues: {', '.join(lint_issues)}")
        return 1

    print('All lint checks passed.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
