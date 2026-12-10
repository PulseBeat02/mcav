# Introduction to Players

MCAV provides a variety of players. All of them follow the same idea: frames and samples come from a source, run through
the pipelines you attach, and the result is shown or sent by your filters.

```{warning}
Release every player when you are done with it by calling `release()`. Players own threads, native resources, and
network connections that are only freed on release.
```

## Video players

Create a video player with one of the factories of `VideoPlayer`:

| Factory                | Backend                                                         | Audio |
|------------------------|-----------------------------------------------------------------|-------|
| `VideoPlayer.ffmpeg()` | The FFmpeg libraries bundled with MCAV; the recommended default | Yes   |
| `VideoPlayer.vlc()`    | VLC, which must be installed or installable (see capabilities)  | Yes   |
| `VideoPlayer.opencv()` | The OpenCV video reader; where the bundled OpenCV build has no file backend, as on Linux, it reads files with the bundled FFmpeg instead | Only there |
| `VideoPlayer.device()` | Cameras and capture cards, played from a `DeviceSource`         | No    |

```{note}
MCAV prepares VLC in the background after `install` returns (see the [installation
lifecycle](instance.md#installation-lifecycle)). When the machine has no VLC, the first start downloads it into the MCAV
cache folder, which can take several minutes. Until VLC is ready, `VideoPlayer.vlc()` throws an `IllegalStateException`
that says VLC is still being prepared; if the preparation finds that VLC is not available on this system, the exception
says so instead. Wait for `api.whenCapabilityReady(Capability.VLC)`, or play with `VideoPlayer.ffmpeg()` in the
meantime.
```

MCAV sends the error messages of the FFmpeg libraries to the `debug` level of the SLF4J logger
`me.brandonli.mcav.loader.FfmpegLogForwarder`, so they stay out of your console unless your logging configuration
enables that level for it. Where VLC uses the same FFmpeg libraries, a VLC play quiets these messages until the next
FFmpeg play starts.

Every video player has three slots: a `VideoAttachableCallback` for the video pipeline, an `AudioAttachableCallback` for
the audio pipeline, and a `DimensionAttachableCallback` for the size frames are scaled to. You can attach pipelines
before starting and swap them while playing.

```{note}
Frames always reach the pipeline as 8-bit BGR images with three channels, and audio always as signed 16-bit
little-endian PCM at 48 kHz with two interleaved channels, whatever the source format is.
```

The example below plays a file for the requested duration with its audio on the speakers of the computer. Run it on a
worker thread; it waits during playback. The `display` filter is yours and shows the frames, for example in a window.
`speakers.start()` throws a `PlayerException` on a machine without a sound device.

```java
  public void playVideoFile(final Path videoFile, final VideoFilter display, final Duration playTime) {
    final VideoPipelineStep videoPipelineStep = VideoPipelineStep.of(display);
    final DirectAudioOutput speakers = new DirectAudioOutput();
    final VideoPlayerMultiplexer player = VideoPlayer.ffmpeg();
    try {
      speakers.start();

      final VideoAttachableCallback videoCallback = player.getVideoAttachableCallback();
      videoCallback.attach(videoPipelineStep);

      final AudioPipelineStep audioPipelineStep = AudioPipelineStep.of(speakers);
      final AudioAttachableCallback audioCallback = player.getAudioAttachableCallback();
      audioCallback.attach(audioPipelineStep);

      final DimensionAttachableCallback dimensionCallback = player.getDimensionAttachableCallback();
      final int width = 640;
      final int height = 360;
      final Dimension resolution = Dimension.of(width, height);
      dimensionCallback.attach(resolution);

      final FileSource source = FileSource.path(videoFile);
      final boolean started = player.start(source);

      if (started) {
        Thread.sleep(playTime);
      }
    } catch (final InterruptedException exception) {
      final Thread current = Thread.currentThread();
      current.interrupt();

      final String message = "Video playback was interrupted!";
      throw new IllegalStateException(message, exception);
    } finally {
      try {
        player.release();
      } finally {
        speakers.release();
      }
    }
  }
```

`start`, `pause`, `resume`, and `seek` return whether they did anything. Once the media has played to its end,
`resume()` returns `false` and does not restart it; call `start` with the source again to play it once more, which is
also how to loop a video.

### Speed, position and volume

The FFmpeg, OpenCV and device players extend `AbstractVideoPlayerCv`, which adds a playback speed and the position:

- `setSpeed(double)` plays media of a known length faster or slower, from `AbstractVideoPlayerCv.MINIMUM_SPEED` (0.5) to
  `MAXIMUM_SPEED` (2), with its sound resampled to match, so faster sound is higher. It returns `false` for a live
  stream or a camera, which cannot be played ahead of itself, and when nothing plays. A seek keeps the speed; new media
  starts at normal speed. `getSpeed()` returns it.
- `getPositionMilliseconds()` returns the timestamp of the last rendered frame, which is where a relative seek starts
  from.

The VLC player keeps its own rate, which it uses to keep picture and sound together, so it does not change speed. The
volume is a filter of the audio pipeline, `VolumeFilter` (see [filters](filters.md#audio-filters)), so it applies to
every player and every audio output behind it.

```java
  private static final Logger LOGGER = LoggerFactory.getLogger(MyPlugin.class);

  public boolean playFaster(final VideoPlayerMultiplexer player) {
    if (player instanceof final AbstractVideoPlayerCv decoded) {
      final long position = decoded.getPositionMilliseconds();
      LOGGER.debug("Speeding up at {} milliseconds.", position);

      final double speed = 1.5;
      return decoded.setSpeed(speed);
    }

    return false;
  }
```

The FFmpeg and VLC players can play video and audio from two different sources and keep them in sync. This is how MCAV
plays the separate streams that yt-dlp resolves for high-quality YouTube videos. The OpenCV and device backends share
the multiplexer interface; the device backend decodes no audio, and the OpenCV backend only where it reads files with
the bundled FFmpeg, as on Linux.

```java
  public boolean playSeparateStreams(final VideoPlayerMultiplexer player, final URI videoUri, final URI audioUri) {
    final UriSource videoSource = UriSource.uri(videoUri);
    final UriSource audioSource = UriSource.uri(audioUri);
    return player.start(videoSource, audioSource);
  }
```

```{warning}
The player reuses the `ImageBuffer` it passes to a video pipeline for the next frame. Copy it with `copy()` if you want
to keep
it.
```

The player reports failures on its threads, such as a broken network stream, to the exception handler, which logs them
by default. Set your own with `player.setExceptionHandler((message, failure) -> ...)`.
Media that the decoder cannot read, such as an MP4 whose index follows its samples on a server that ignores HTTP range
requests, ends the play with the report `Failed to decode media.` A play whose media, or whose separate audio source,
has a known length and yields no frame from its start is reported once, and `seek` then returns `false`, so a loop does
not start it again.

## Image players

The `ImagePlayer` plays frames generated by your code through a video pipeline, at the frame rate of the source. This is
useful for charts, screen captures, or anything else you can draw.

The `chartSupplier` returns the next 640 by 360 frame as a `BufferedImage` and the player calls it once per frame;
release the returned player when the chart should stop.

```java
  public ImagePlayer playChart(final ImageSupplier chartSupplier, final VideoFilter display) {
    final int width = 640;
    final int height = 360;
    final FrameSource frameSource = FrameSource.image(chartSupplier, width, height);
    final VideoPipelineStep videoPipelineStep = VideoPipelineStep.of(display);
    final ImagePlayer player = ImagePlayer.player();

    final VideoAttachableCallback videoCallback = player.getVideoAttachableCallback();
    videoCallback.attach(videoPipelineStep);

    player.start(frameSource);

    return player;
  }
```

To play an animated GIF, decode it into a `DynamicImageBuffer` and wrap it in a `RepeatingFrameSource`, which loops the
animation forever at its own frame rate. The source hands the same shared pixel arrays to the pipeline in every loop, so
filters must not write into `getPixels()` (see [reading pixels](image.md#reading-pixels)).

The animation must stay open while it plays, so the example below plays it for a fixed time, releases the player, and
only then closes the animation:

```java
  public void playGif(final Path gifFile, final VideoFilter display, final Duration playTime) {
    final FileSource file = FileSource.path(gifFile);
    try (final DynamicImageBuffer gif = DynamicImageBuffer.path(file)) {
      final RepeatingFrameSource frameSource = RepeatingFrameSource.repeating(gif);
      final VideoPipelineStep videoPipelineStep = VideoPipelineStep.of(display);
      final ImagePlayer player = ImagePlayer.player();

      final VideoAttachableCallback videoCallback = player.getVideoAttachableCallback();
      videoCallback.attach(videoPipelineStep);

      try {
        player.start(frameSource);
        Thread.sleep(playTime);
      } catch (final InterruptedException exception) {
        final Thread current = Thread.currentThread();
        current.interrupt();

        final String message = "GIF playback was interrupted!";
        throw new IllegalStateException(message, exception);
      } finally {
        player.release();
      }
    }
  }
```

The FFmpeg player can play GIFs as well.
