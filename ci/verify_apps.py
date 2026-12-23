import argparse
from importlib import import_module
import json
from pathlib import Path
import shutil
import sys


def verify_apps(source: Path, sdk: Path, work: Path) -> None:
    sys.path.insert(0, str(source / "scripts"))
    sys.path.insert(0, str(source / "build-common/python"))
    sdk_inputs = import_module("inputs")
    sdk_tests = import_module("test_sdk")

    work.mkdir(parents=True, exist_ok=True)
    maven = work / "maven"
    maven.mkdir(exist_ok=True)
    records = json.loads(
        (source / "locks/verification.json").read_text(encoding="utf-8")
    )
    sdk_inputs.fetch_all(
        [(maven / "dependencies" / path, entry) for path, entry in records.items()]
    )
    agp = sdk_inputs.release()["components"]["agp"]["name"]
    version = agp.removeprefix("aosstudio-agp-").removesuffix("-maven.zip")
    shutil.copytree(sdk / "agp" / version / "maven", maven / "agp")
    gradle_release = sdk_inputs.release()["components"]["gradle"]
    gradle_archive = work / gradle_release["name"]
    sdk_inputs.fetch_all([(gradle_archive, gradle_release)])
    sdk_inputs.unpack(gradle_archive, work / "gradle", "gradle-9.6.0")

    args = argparse.Namespace(
        runtime=None,
        jdk=sdk.parent / "jdk",
        inputs=maven,
        gradle=work / "gradle",
        native_libs=None,
        native_feed=True,
        reference_sdk=None,
        project=source / "examples" / "built-in",
        external_kotlin_project=source / "examples" / "external",
    )
    cache = work / "gradle-cache"
    cache.mkdir()
    output = work / "builds"
    try:
        print(sdk_tests.build_samples(args, sdk, output, cache, repeats=1))
    except ValueError:
        for log in sorted(output.glob("*.log")):
            print(log.name, log.read_text(encoding="utf-8", errors="replace")[-6000:])
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description="Build apps with the Action's SDK.")
    parser.add_argument("--sdk-source", required=True, type=Path)
    parser.add_argument("--android-home", required=True, type=Path)
    parser.add_argument("--work", required=True, type=Path)
    args = parser.parse_args()
    verify_apps(
        args.sdk_source.resolve(strict=True),
        args.android_home.resolve(strict=True),
        args.work.resolve(),
    )


if __name__ == "__main__":
    main()
