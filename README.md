[![CodeFactor](https://www.codefactor.io/repository/github/pulsebeat02/mcav/badge
)](https://www.codefactor.io/repository/github/pulsebeat02/mcav)
[![Build](https://github.com/PulseBeat02/mcav/actions/workflows/build.yml/badge.svg
)](https://github.com/PulseBeat02/mcav/actions)
[![Quality Gate Status](https://sonarcloud.io/api/project_badges/measure?project=PulseBeat02_mcav&metric=alert_status
)](https://sonarcloud.io/summary/new_code?id=PulseBeat02_mcav)

# MCAV

- Documentation: https://mcav.readthedocs.io/en/latest/intro.html
- GitHub: https://github.com/PulseBeat02/mcav
- CI: https://github.com/PulseBeat02/mcav/actions
- Support: https://discord.gg/cUMB6kCsh6
- Donate: https://ko-fi.com/pulsebeat_02

---

MCAV (pronounced EM CAV) is a multimedia library and plugin for Java and the successor of EzMediaCore2. MCAV uses
several low-level libraries, such as [FFmpeg](https://ffmpeg.org/), [OpenCV](https://opencv.org/) and LibVLC (from [VLC
media player](https://www.videolan.org/vlc/)), to play media for developers and users. MCAV also renders web pages with
an embedded Chromium through [JCEF](https://github.com/chromiumembedded/java-cef), and virtual machines through
[QEMU](https://www.qemu.org/), each with their sound. The library and the plugin both support all of this.

For media playback, it supports several thousand websites, listed
[here](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md), among them YouTube, Twitch, SoundCloud and CNN.
You can also play local files, stream from IP cameras and capture cards, screen-share through an OBS virtual camera, and
show web pages, virtual machines and VNC desktops. The audio plays through audio devices, a web page, [Simple
Voice Chat](https://modrinth.com/plugin/simple-voice-chat) in Minecraft, or a Discord bot in voice channels. Read the
[documentation](https://mcav.readthedocs.io/en/latest/intro.html) for more information.

---

### Requirements

- JDK 25 or newer
- Windows, macOS, or Linux (x86-64 or ARM64)

> [!NOTE]
> Core file playback works on headless servers without a display or sound device, and MCAV never runs an administrative
> package installer. JavaCPP publishes no FFmpeg and OpenCV builds for FreeBSD or for Windows on ARM64, and MCAV needs
> them to install, so there `install()` fails with an `MCAVLoadingException` whose cause names the platform, and you
> cannot use MCAV there.

---

### Modules

MCAV consists of these modules.

| Module | Description |
|--------|-------------|
| [`mcav-common`](mcav-docs/library/instance.md) | The core library for players, pipelines, filters, dithering, yt-dlp, and audio and FFmpeg utilities. |
| [`mcav-docs`](mcav-docs/intro.md) | The documentation and tutorials, built with Sphinx and Jupyter Book. |
| [`mcav-bukkit`](mcav-docs/bukkit/bukkit.md) | Video and images in Minecraft, audio resource packs, and the MCV2 codec. |
| [`mcav-installer`](mcav-docs/library/installer.md) | Downloads and loads the libraries each module needs. |
| [`mcav-discord`](mcav-docs/library/discord.md) | Audio in Discord voice channels through the Java Discord API. |
| [`mcav-http`](mcav-docs/library/http.md) | Streams PCM audio to a web page, with a Spring Boot back-end and a TypeScript front-end. |
| [`mcav-browser`](mcav-docs/library/browser.md) | Web pages and their sound through embedded Chromium, with no JVM options. |
| [`mcav-vnc`](mcav-docs/library/vnc.md) | Captures video and controls remote VNC desktops. |
| [`mcav-vm`](mcav-docs/library/vm.md) | Runs QEMU virtual machines with their display and sound. |
| [`mcav-lwjgl`](mcav-docs/library/lwjgl.md) | Video and images in OpenGL textures through LWJGL. |
| [`mcav-voicechat`](mcav-docs/library/voicechat.md) | Audio through Simple Voice Chat. |
| [`mcav-mod`](mcav-docs/mcv2.md#the-client-mod-for-iris-shader-players) | The optional Fabric and NeoForge client mod for MCV2 with Iris shaders. |
| [`mcav-jcstress`](mcav-docs/library/compile.md) | Concurrency tests on OpenJDK's jcstress harness; MCAV does not publish this module. |
| [`mcav-plugin`](mcav-docs/plugin/plugin.md) | A Paper 26.3 plugin that uses the features of MCAV. |

---

### Building from source

Running Gradle needs a JDK 17 or newer and network access, but no credentials. Full coverage also needs a machine where
all runtime tests can run, as the rest of this section describes. Clone the repository and build it:

```bash
git clone https://github.com/PulseBeat02/mcav.git
cd mcav
./gradlew build
```

The plugin jar is `mcav-plugin/build/libs/mcav-plugin-<version>-all.jar`. Gradle downloads the Java 25 toolchain through
foojay when the machine has none, and Node.js 24.21.0 into `build/tools/node/24.21.0` for the formatter and the web page
of `mcav-http`. It downloads Zig 0.16.0 from ziglang.org, verifies its pinned SHA-256, and compiles MCV2's six native
libraries from `mcav-bukkit/src/main/native/mcv2`. A failed download or compilation fails the build. Gradle caches the
compiler in `mcav-bukkit/build/tools/zig/0.16.0`; `ZIG` can name an installed Zig 0.16.0. Gradle also downloads
checksum-verified uv 0.12.23 into `build/tools/uv/0.12.23`, and uv installs Python 3.13.16 and the hash-locked packages
of `requirements.lock` into `build/tools/python/3.13.16`, the one environment of the documentation, the Python codec
tests and clang-format; `UV` can name an installed uv 0.12.23. These tools need no separate installation. `build` writes
the documentation to `mcav-docs/build/html`; `:mcav-docs:build` builds only the documentation. Open `index.html` to read
it.

`build` also runs the Python codec tests of `mcav-bukkit/src/test/python` with pytest, in parallel processes, and checks
with clang-format 18.1.8, from the same lock, that the MCV2 native sources are formatted. To format them, run:

```bash
./gradlew :mcav-bukkit:formatMcv2Natives
```

`CLANG_FORMAT` can name an installed clang-format 18.1.8; Windows on ARM64 needs it, as no clang-format 18.1.8 package
exists for it. Both tasks check the reported version first. The [MCV2
tools](https://mcav.readthedocs.io/en/latest/mcv2.html#reproducing-the-measurements-and-figures) describe the other
codec checks.

The project builds on Windows, macOS or Linux. Tests that need another operating system, or a program the machine lacks
(VLC, QEMU, a display), skip themselves. `build` also enforces the coverage lint, where those skipped tests leave gaps.
On such a machine, use:

```bash
./gradlew build -Pmcav.coverage=false
```

Check the task plans for publishing the library modules and for the plugin's end-to-end test:

```bash
./gradlew publishLibraries --dry-run
./gradlew :mcav-plugin:e2eTest -Pmcav.e2e=true -Pmcav.acceptMinecraftEula=true --dry-run
```

Remove `--dry-run` to run either task. Publishing needs repository credentials. The end-to-end test downloads and starts
Paper and Simple Voice Chat; its EULA flag accepts the [Minecraft EULA](https://aka.ms/MinecraftEULA).
[`CONTRIBUTING.md`](CONTRIBUTING.md) describes the tests, the coverage lint, the property, fuzz and concurrency tests,
mutation testing, the end-to-end test of the plugin and publishing.

---

### Contributing

MCAV is looking for contributors to help improve the library and plugin. It needs

- Web Developers (TypeScript, React, Next.js) to help improve the front-end of the HTTP module.
- Back-end Developers (Java, Spring Boot) to help improve the back-end of the HTTP module.
- Java Developers to help improve the core library.
- Bukkit Developers to help improve the Bukkit module and the MCAV plugin.
- Writers to help improve the documentation and tutorials.
- Testers to help test the library and plugin.
- Content Creators to help promote the library and plugin.
- Anyone else who wants to help.

---

### Licensing

MCAV integrates several libraries, each under a license that depends on which parts MCAV incorporates. The following
table lists the libraries MCAV uses and their licenses.

| Library                                                | License                                                     |
|--------------------------------------------------------|-------------------------------------------------------------|
| [VideoLAN/VLC](https://code.videolan.org/videolan/vlc) | [GPLv2](https://www.gnu.org/licenses/old-licenses/gpl-2.0.html) (or later) |
| [FFmpeg/FFmpeg](https://git.ffmpeg.org/ffmpeg.git) | [LGPLv2.1+ or GPLv2+, depending on build options](https://ffmpeg.org/legal.html) |
| [OpenCV/OpenCV](https://github.com/opencv/opencv)      | [Apache 2](https://opensource.org/license/apache-2-0)       |
| [caprica/vlcj](https://github.com/caprica/vlcj)        | [GPLv3](https://www.gnu.org/licenses/gpl-3.0.html)            |
| [bytedeco/javacv](https://github.com/bytedeco/javacv)  | [Apache 2](https://opensource.org/license/apache-2-0)       |
| [yt-dlp/yt-dlp](https://github.com/yt-dlp/yt-dlp)      | [Unlicense](https://opensource.org/license/unlicense)       |
| [chromiumembedded/java-cef](https://github.com/chromiumembedded/java-cef) | [BSD 3-Clause](https://opensource.org/license/bsd-3-clause) |
| [jcefmaven/jcefmaven](https://github.com/jcefmaven/jcefmaven) | [Apache 2](https://opensource.org/license/apache-2-0)       |
| [Bukkit/Bukkit](https://github.com/Bukkit/Bukkit)      | [GPLv3](https://www.gnu.org/licenses/gpl-3.0.html)            |

As a result, MCAV licenses the library under the GPLv3 license shown [here](LICENSE). The [Apache
2](https://opensource.org/license/apache-2-0) License is compatible with the
[GPLv3](https://www.gnu.org/licenses/gpl-3.0.html) license, but not the
[GPLv2](https://www.gnu.org/licenses/old-licenses/gpl-2.0.html) license. You should license your project under the
[GPLv3](https://www.gnu.org/licenses/gpl-3.0.html) license or any other license that is compatible with the
[GPLv3](https://www.gnu.org/licenses/gpl-3.0.html) license.

[`THIRD-PARTY-NOTICES.md`](THIRD-PARTY-NOTICES.md), which the library and plugin jars carry in `META-INF/`, lists the
third-party code that MCAV's jars bundle, with its licenses, and what MCAV downloads while it runs.

---

### Contributors and acknowledgments

| Developer                                               | Contribution                                   |
|---------------------------------------------------------|------------------------------------------------|
| [BananaPuncher714](https://github.com/BananaPuncher714) | Original Inspiration                           |
| [Jetp250](https://github.com/jetp250)                   | Implemented Java Floyd-Steinberg dithering     |
| [Emilyy](https://github.com/emilyy-dev)                 | Assisted with implementation and testing       |
| [Conclure](https://github.com/Conclure)                 | Assisted with Maven to Gradle migration        |
| [itxfrosty](https://github.com/itxfrosty)               | Developed a Discord bot for music integration  |
| [Rouge_Ram](https://rogueram.xyz/index.html)            | Developed a Discord bot used in Discord Server |

| Sponsor        | Donation |
|----------------|----------|
| Vijay Pondini  | $10.00   |
| Matthew Holden | $6.00    |

---

### MCAV projects

| Project                                                   | Description                            |
|-----------------------------------------------------------|----------------------------------------|
| [MakiDesktop](https://github.com/ayunami2000/MakiDesktop) | Controlling VNC through Minecraft Maps |
| [MakiScreen](https://github.com/makifoxgirl/MakiScreen)   | Streaming OBS onto Minecraft Maps      |
