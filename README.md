# AOSStudio Setup Action

Install Android SDK packages on a Linux x86-64 runner with glibc, Python 3.12 or newer and curl. The action uses the [AOSStudio SDK catalog](https://github.com/aosstudio/sdk/releases/tag/latest) and a private JDK for package management. It preserves your project's Java settings.

Use the same package IDs in the `packages` input and in later `sdkmanager` steps.

```yaml
- uses: aosstudio/setup-aosp@main
  with:
    packages: 'platforms;android-37.0 build-tools;36.0.0 platform-tools cmake;3.31.6'

- run: sdkmanager --install 'ndk;28.2.13676358'
```

The action sets `ANDROID_HOME` and `ANDROID_SDK_ROOT` and adds the SDK tools to `PATH`. Set up Java separately for Gradle builds. To see available versions, run `sdkmanager --list`.

The action accepts the inputs of [android-actions/setup-android v4](https://github.com/android-actions/setup-android) for packages available in the AOSStudio catalog.

- `packages` defaults to `platform-tools`. Use an empty string for Command-Line Tools alone. The obsolete `tools` package is skipped with a warning.
- `cmdline-tools-version` takes an SDK version such as `24.0`. The action reports the installed version in the `ANDROID_COMMANDLINE_TOOLS_VERSION` output.
- `accept-android-sdk-licenses` and `log-accepted-android-sdk-licenses` are accepted and ignored.

[LICENSE](LICENSE) covers this action and its helper scripts. The JDK and SDK packages retain their respective licenses.
