import hashlib
import os
from pathlib import Path
import subprocess
import tarfile
from tempfile import TemporaryDirectory
from zipfile import ZipFile

CLI_VERSION = "24.0"
JDK_URL = "https://github.com/aosstudio/jdk/releases/download/v21.0.13.1%2B2-1/aosstudio-jdk-21.0.13.1-2-x86_64-linux-gnu.tar.gz"
JDK_SHA256 = "8f00f0ccd3a0d5fa5374a9de12baf199b119b0228ae1370c38ffb36f0a789333"
CLI_URL = f"https://github.com/aosstudio/cmdline-tools/releases/download/v{CLI_VERSION}-2/aosstudio-cmdline-tools-{CLI_VERSION}-x86_64-linux-gnu.zip"
CLI_SHA256 = "5d6e9261424c70ac0629a5e138fd0577c2704317b6738a21bb5f256a669b57ba"


def download(url: str, path: Path, digest: str) -> None:
    subprocess.run(
        [
            "curl",
            "--fail",
            "--silent",
            "--show-error",
            "--location",
            "--retry",
            "3",
            "--connect-timeout",
            "30",
            "--proto",
            "=https",
            "--proto-redir",
            "=https",
            "--output",
            path,
            url,
        ],
        check=True,
    )
    with path.open("rb") as source:
        if hashlib.file_digest(source, "sha256").hexdigest() != digest:
            raise ValueError(f"SHA-256 mismatch for {url}")


def write_cli_feed(tools: Path, package: str) -> None:
    # Both repository schemas and the add-on list are queried by sdkmanager.
    major, minor = CLI_VERSION.split(".")
    (tools.parent / "addons_list-7.xml").write_text(
        '<sdk-addons-list xmlns="http://schemas.android.com/sdk/android/addons-list/7"/>',
        encoding="utf-8",
    )
    for schema in (3, 4):
        (tools.parent / f"repository2-{schema}.xml").write_text(
            f"""<s:sdk-repository xmlns:s="http://schemas.android.com/sdk/android/repo/repository2/0{schema}"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xmlns:g="http://schemas.android.com/repository/android/generic/02">
  <remotePackage path="{package}">
    <type-details xsi:type="g:genericDetailsType"/>
    <revision><major>{major}</major><minor>{minor}</minor></revision>
    <display-name>{package}</display-name>
    <archives><archive><complete>
      <size>{tools.stat().st_size}</size>
      <checksum type="sha-256">{CLI_SHA256}</checksum>
      <url>{tools.name}</url>
    </complete></archive></archives>
  </remotePackage>
</s:sdk-repository>""",
            encoding="utf-8",
        )


def bootstrap(sdk: Path, version: str, packages: list[str]) -> None:
    with TemporaryDirectory(dir=sdk.parent) as directory:
        work = Path(directory)
        archive = work / "jdk.tar.gz"
        download(JDK_URL, archive, JDK_SHA256)
        with tarfile.open(archive) as jdk_tar:
            jdk_tar.extractall(sdk.parent / "jdk", filter="data")
        tools = work / "tools.zip"
        download(CLI_URL, tools, CLI_SHA256)
        with ZipFile(tools) as cli:
            cli.extractall(work)
        manager = work / "cmdline-tools/bin/sdkmanager"
        manager.chmod(0o755)
        sdk.mkdir()
        requested = [f"cmdline-tools;{version}", *packages]
        package = f"cmdline-tools;{CLI_VERSION}"
        if package in requested:
            write_cli_feed(tools, package)
            subprocess.run(
                [manager, f"--sdk_root={sdk}", "--install", package],
                env={**os.environ, "SDK_TEST_BASE_URL": work.as_uri() + "/"},
                check=True,
            )
            requested = [p for p in requested if p != package]
        if requested:
            subprocess.run(
                [manager, f"--sdk_root={sdk}", "--install", *requested], check=True
            )
