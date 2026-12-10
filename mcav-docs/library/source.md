# Introduction to Sources

A source describes what a player plays: a local file, a URL, a capture device, a raw FFmpeg input, or frames your code
generates. Sources are small immutable descriptions; the player opens them when it starts.

| Source                | Created with                                         | Played by                          |
|-----------------------|------------------------------------------------------|------------------------------------|
| `FileSource`          | `FileSource.path(path)` with a `Path`                | FFmpeg, VLC, OpenCV                |
| `UriSource`           | `UriSource.uri(uri)` with a `URI`                    | FFmpeg, VLC; OpenCV with a compatible URL backend |
| `DeviceSource`        | `DeviceSource.device(0)`                             | `VideoPlayer.device()`             |
| `FfmpegDirectSource`  | `FfmpegDirectSource.mrl("desktop", "gdigrab")`       | `VideoPlayer.ffmpeg()`             |
| `FrameSource`         | `FrameSource.supplier(...)` or `FrameSource.image(...)` | `ImagePlayer`                   |
| `BrowserSource`       | `BrowserSource.uri(...)`                             | `BrowserPlayer`                    |

```java
  public boolean playExampleVideo(final VideoPlayer player) {
    final String address = "https://example.com/video.mp4";
    final URI sourceUri = URI.create(address);
    final UriSource source = UriSource.uri(sourceUri);
    return player.start(source);
  }
```

Resolve a `UriSource` that points at a web page rather than a media file, such as a YouTube video, with
[yt-dlp](yt-dlp.md) first. `isDirect()` tells the two apart by the file extension of the URL.

## Detecting sources

To turn text entered by a user into a source, use the `SourceDetectionHelper`. It recognizes paths of existing regular
files, `http`, `https` and `rtsp` URLs with a host, device numbers, and FFmpeg inputs written as `format||input`, such
as `dshow||video=OBS Virtual Camera`, and returns an empty `Optional` for any other input:

```java
  public Optional<Source> parseUserInput(final String input) {
    final SourceDetectionHelper helper = new SourceDetectionHelper();
    final Optional<Source> detected = helper.detectSource(input);
    return detected;
  }
```
