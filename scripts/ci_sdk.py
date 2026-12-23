import argparse
import fcntl
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tarfile
from tempfile import mkdtemp
from zipfile import BadZipFile

from sdk_inputs import CLI_VERSION, bootstrap

SCRIPTS = Path(__file__).resolve().parent


def required_environment(name: str) -> str:
    value = os.environ.get(name)
    if not value or "\n" in value or "\r" in value:
        raise ValueError(f"Set {name} to a single nonempty value")
    return value


def requested_packages(packages: list[str]) -> list[str]:
    if "tools" in packages:
        print("::warning::Skipping obsolete SDK package 'tools'", file=sys.stderr)
    for package in packages:
        if package.startswith("-"):
            raise ValueError(f"Expected a package ID, got {package}")
    return [p for p in packages if p != "tools"]


def configure_manager(sdk: Path) -> None:
    # Only this subprocess uses the private JDK and Android preferences.
    os.environ.update(
        JAVA_HOME=str(sdk.parent / "jdk"),
        ANDROID_HOME=str(sdk),
        ANDROID_SDK_ROOT=str(sdk),
        ANDROID_USER_HOME=str(sdk.parent / "android-user"),
    )


def append_runner_file(name: str, values: list[str]) -> None:
    with Path(required_environment(name)).open("a", encoding="utf-8") as output:
        for value in values:
            if "\n" in value or "\r" in value:
                raise ValueError(f"Cannot export a multiline path through {name}")
            output.write(f"{value}\n")


def setup() -> None:
    if sys.platform != "linux" or platform.machine() != "x86_64":
        raise ValueError("The AOSStudio SDK Release targets Linux x86-64")
    run_directory = Path(required_environment("RUNNER_TEMP")).resolve(strict=True)
    for name in ("GITHUB_ENV", "GITHUB_PATH", "GITHUB_OUTPUT"):
        required_environment(name)
    version = os.environ.get("AOS_SDK_CMDLINE_VERSION", "").strip() or CLI_VERSION
    if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)*", version):
        raise ValueError("Malformed Command-Line Tools version")
    packages = os.environ.get("AOS_SDK_PACKAGES", "platform-tools").split()
    state = Path(mkdtemp(prefix="aos-sdk-", dir=run_directory))
    sdk = state / "sdk"
    try:
        configure_manager(sdk)
        bootstrap(sdk, version, requested_packages(packages))
        if not (sdk / "cmdline-tools" / version / "bin/sdkmanager").is_file():
            raise ValueError(f"Command-Line Tools {version} was not installed")
    except (
        OSError,
        ValueError,
        subprocess.CalledProcessError,
        tarfile.TarError,
        BadZipFile,
    ):
        shutil.rmtree(state)
        raise
    tools = sdk / "cmdline-tools" / version / "bin"
    append_runner_file(
        "GITHUB_ENV",
        [
            f"ANDROID_HOME={sdk}",
            f"ANDROID_SDK_ROOT={sdk}",
            f"AOS_SDK_MANAGED_ROOT={sdk}",
            f"AOS_SDK_INSTALLED_CLI={version}",
        ],
    )
    append_runner_file(
        "GITHUB_PATH", [str(tools), str(sdk / "platform-tools"), str(SCRIPTS / "bin")]
    )
    append_runner_file(
        "GITHUB_OUTPUT", [f"ANDROID_COMMANDLINE_TOOLS_VERSION={version}"]
    )


def manage(arguments: list[str]) -> None:
    parser = argparse.ArgumentParser(
        prog="sdkmanager", description="Install SDK packages."
    )
    command = parser.add_mutually_exclusive_group()
    command.add_argument("--install", action="store_true")
    for flag in ("--version", "--list", "--list_installed"):
        command.add_argument(flag, dest="query", action="store_const", const=flag)
    parser.add_argument("--sdk_root", type=Path)
    parser.add_argument("packages", nargs="*")
    options = parser.parse_args(arguments)
    sdk = Path(required_environment("AOS_SDK_MANAGED_ROOT")).resolve(strict=True)
    if options.sdk_root is not None and options.sdk_root.resolve() != sdk:
        raise ValueError(f"SDK package manager is configured for {sdk}")
    version = required_environment("AOS_SDK_INSTALLED_CLI")
    manager = sdk / "cmdline-tools" / version / "bin/sdkmanager"
    if options.query:
        if options.packages:
            parser.error("Unexpected package arguments")
        flags = [options.query]
    else:
        if not options.packages:
            parser.error("Specify one or more packages to install")
        packages = requested_packages(options.packages)
        if not packages:
            return
        flags = ["--install", *packages]
    configure_manager(sdk)
    with (sdk.parent / "install.lock").open("a", encoding="utf-8") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        subprocess.run([manager, f"--sdk_root={sdk}", *flags], check=True)


def main() -> int:
    try:
        if sys.argv[1:] == ["setup"]:
            setup()
        elif sys.argv[1:2] == ["manage"]:
            manage(sys.argv[2:])
        else:
            raise ValueError("Use the setup action or sdkmanager")
    except (
        OSError,
        ValueError,
        subprocess.CalledProcessError,
        tarfile.TarError,
        BadZipFile,
    ) as error:
        print(f"SDK setup failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
