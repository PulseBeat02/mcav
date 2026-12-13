/*
 * This file is part of mcav, a media playback library for Java
 * Copyright (C) Brandon Li <https://brandonli.me/>
 *
 * This program is free software: you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation, either version 3 of the License, or
 * (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 * GNU General Public License for more details.
 *
 * You should have received a copy of the GNU General Public License
 * along with this program.  If not, see <https://www.gnu.org/licenses/>.
 */
package me.brandonli.mcav.bukkit.media.mcv3;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.EnumSet;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.concurrent.ForkJoinPool;
import java.util.stream.Stream;
import java.util.zip.CRC32;
import me.brandonli.mcav.bukkit.media.mcv2.Mcv2;
import me.brandonli.mcav.bukkit.media.mcv2.Mcv2Decoder;
import me.brandonli.mcav.bukkit.media.mcv2.Mcv2Exception;
import me.brandonli.mcav.bukkit.media.mcv2.Mcv2FileEncoder;
import me.brandonli.mcav.bukkit.media.mcv2.Mcv2Receiver;
import me.brandonli.mcav.bukkit.media.mcv3.transport.MapAlphabet;
import me.brandonli.mcav.bukkit.media.mcv3.transport.TransportPages;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

final class Mcv3ForkEqualityTest {

  private static final long MCV2_FRAME_MAGIC = 0x3256434DL;
  private static final long MCV3_FRAME_MAGIC = 0x3356434DL;

  private static final long MCV2_PAGE_MAGIC = 0x3150434DL;
  private static final long MCV3_PAGE_MAGIC = 0x3350434DL;

  private static final int MAGIC_OFFSET = 0;
  private static final int VERSION_OFFSET = 4;
  private static final int CHECKSUM_OFFSET = 28;

  private static final long FRAME_VERSION = 3;
  private static final byte PAGE_VERSION = 1;

  private static final long STREAM_ID = 7;

  private static final Set<Integer> LEAF_MODES = Set.of(
    Mcv3Decoder.MODE_SKIP,
    Mcv3Decoder.MODE_MOTION,
    Mcv3Decoder.MODE_SOLID,
    Mcv3Decoder.MODE_PALETTE,
    Mcv3Decoder.MODE_PATTERN,
    Mcv3Decoder.MODE_COMPACT
  );

  private static final String CROP_SOURCE_PATH = "encoder/crop-320x180x4.rgb";
  private static final int CROP_WIDTH = 320;
  private static final int CROP_HEIGHT = 180;
  private static final int CROP_FRAMES = 4;

  private static final int SCENE_WIDTH = 192;
  private static final int SCENE_HEIGHT = 128;
  private static final int SCENE_FRAMES = 6;
  private static final int SCENE_PAN = 3;

  private static final int ODD_WIDTH = 100;
  private static final int ODD_HEIGHT = 70;
  private static final int ODD_FRAMES = 5;
  private static final int ODD_PAN = 5;

  private static final int LONG_SIDE = 32;
  private static final int FRAMES_PAST_THE_KEYFRAME_INTERVAL = 125;
  private static final int LONG_PAN = 1;

  private static final int LARGE_WIDTH = 640;
  private static final int LARGE_HEIGHT = 360;
  private static final int LARGE_FRAMES = 4;
  private static final int STILL_PAN = 0;

  private static final int KEYFRAME_PAGES = 2;
  private static final int PREDICTED_PAGES = 1;

  private static final int FILE_SIDE = 256;
  private static final int FILE_FRAMES = 6;

  private static final int ENCODER_THREADS = 3;
  private static final int POOL_THREADS = 2;

  private static final ForkJoinPool POOL = ForkJoinPool.commonPool();

  private static final FrameLimits NO_LIMITS = new FrameLimits(0, 0);

  private static final List<Profile> PROFILES = List.of(
    new Profile(Mcv2.Settings.DEFAULT, Mcv3.Settings.DEFAULT),
    new Profile(Mcv2.Settings.FAST, Mcv3.Settings.FAST)
  );

  private static final Path MCV2_NATIVES_FOLDER = Path.of("build", "mcv2-natives");
  private static final String NATIVE_DESCRIPTION_PREFIX = "native ";

  private static final Path MCV2_FIXTURES = Path.of("src", "test", "resources", "mcv2");
  private static final Path MCV3_FIXTURES = Path.of("src", "test", "resources", "mcv3");
  private static final String STREAM_SUFFIX = ".mcs";

  @AfterEach
  void restoreKernels() {
    this.installKernels(Mcv3.NATIVE_AUTO);
  }

  @ParameterizedTest(name = "{0}")
  @ValueSource(strings = { Mcv3.NATIVE_OFF, Mcv3.NATIVE_AUTO })
  void shouldEncodeFramesEqualToMcv2ExceptForTheMagic(final String kernels) {
    this.installKernels(kernels);

    for (final Clip clip : this.createClips()) {
      this.assertEveryProfileEqualToMcv2(clip);
    }
  }

  @Test
  void shouldCoverEveryLeafModeAndBothFrameKinds() {
    this.installKernels(Mcv3.NATIVE_OFF);

    final List<byte[]> frames = this.encodeEveryClipWithMcv3();
    final Set<Integer> modes = this.findLeafModes(frames);
    final boolean everyMode = modes.containsAll(LEAF_MODES);
    assertTrue(everyMode, "Leaf modes %s must include every mode!".formatted(modes));

    final Set<Mcv3FrameKind> kinds = this.findFrameKinds(frames);
    final Set<Mcv3FrameKind> expectedKinds = EnumSet.allOf(Mcv3FrameKind.class);
    assertEquals(expectedKinds, kinds);
  }

  @ParameterizedTest(name = "{0}")
  @ValueSource(strings = { Mcv3.NATIVE_OFF, Mcv3.NATIVE_AUTO })
  void shouldDecodeBothStreamsToTheSamePictures(final String kernels) {
    this.installKernels(kernels);

    for (final Clip clip : this.createClips()) {
      final List<byte[]> mcv2Frames = this.encodeWithMcv2(clip, Mcv2.Settings.DEFAULT, NO_LIMITS);
      final List<byte[]> mcv3Frames = this.encodeWithMcv3(clip, Mcv3.Settings.DEFAULT, NO_LIMITS);
      this.assertSamePictures(mcv2Frames, mcv3Frames);
    }
  }

  @Test
  void shouldSplitFramesIntoPagesEqualToMcv2ExceptForTheMagics() {
    this.installKernels(Mcv3.NATIVE_OFF);

    final Clip clip = this.createScenes(LARGE_WIDTH, LARGE_HEIGHT, LARGE_FRAMES, STILL_PAN);
    final List<byte[]> mcv2Frames = this.encodeWithMcv2(clip, Mcv2.Settings.DEFAULT, NO_LIMITS);
    final List<byte[]> mcv3Frames = this.encodeWithMcv3(clip, Mcv3.Settings.DEFAULT, NO_LIMITS);
    int largestPageCount = 0;
    for (int index = 0; index < mcv3Frames.size(); index++) {
      final int pageCount = this.assertPagesEqualToMcv2(mcv2Frames.get(index), mcv3Frames.get(index));
      largestPageCount = Math.max(largestPageCount, pageCount);
    }

    final boolean multiplePages = largestPageCount > 1;
    assertTrue(multiplePages);
  }

  @ParameterizedTest(name = "{0}")
  @ValueSource(strings = { Mcv3.NATIVE_OFF, Mcv3.NATIVE_AUTO })
  void shouldEncodeAPageSlotLimitedStreamLikeMcv2(final String kernels) {
    this.installKernels(kernels);

    final int capacity = TransportPages.capacity();
    final FrameLimits limits = new FrameLimits(KEYFRAME_PAGES * capacity, PREDICTED_PAGES * capacity);
    final Clip still = this.createScenes(LARGE_WIDTH, LARGE_HEIGHT, LARGE_FRAMES, STILL_PAN);
    final List<byte[]> stillFrames = this.assertLimitedLikeMcv2(still, limits);
    final Set<Mcv3FrameKind> stillKinds = this.findFrameKinds(stillFrames.subList(1, stillFrames.size()));
    final Set<Mcv3FrameKind> expectedStillKinds = EnumSet.of(Mcv3FrameKind.PREDICTED);
    assertEquals(expectedStillKinds, stillKinds);

    final Clip panning = this.createScenes(LARGE_WIDTH, LARGE_HEIGHT, LARGE_FRAMES, SCENE_PAN);
    final List<byte[]> panningFrames = this.assertLimitedLikeMcv2(panning, limits);
    final Set<Mcv3FrameKind> panningKinds = this.findFrameKinds(panningFrames.subList(1, panningFrames.size()));
    final Set<Mcv3FrameKind> expectedPanningKinds = EnumSet.of(Mcv3FrameKind.KEYFRAME);
    assertEquals(expectedPanningKinds, panningKinds);
  }

  @Test
  void shouldRejectTheFramesAndPagesOfTheOtherCodec() {
    this.installKernels(Mcv3.NATIVE_OFF);

    final Clip clip = this.createScenes(SCENE_WIDTH, SCENE_HEIGHT, SCENE_FRAMES, SCENE_PAN);
    final byte[] mcv2Frame = this.encodeWithMcv2(clip, Mcv2.Settings.DEFAULT, NO_LIMITS).getFirst();
    final byte[] mcv3Frame = this.encodeWithMcv3(clip, Mcv3.Settings.DEFAULT, NO_LIMITS).getFirst();
    assertThrows(Mcv3Exception.class, () -> Mcv3Decoder.parse(mcv2Frame));
    assertThrows(Mcv2Exception.class, () -> Mcv2Decoder.parse(mcv3Frame));
    assertThrows(Mcv3Exception.class, () -> new Mcv3Receiver().accept(mcv2Frame));
    assertThrows(Mcv2Exception.class, () -> new Mcv2Receiver().accept(mcv3Frame));
    assertThrows(Mcv3Exception.class, () -> TransportPages.makePages(mcv2Frame, STREAM_ID));

    final byte[] mcv2Page = this.makeMcv2Pages(mcv2Frame).getFirst();
    final byte[] mcv3Page = TransportPages.makePages(mcv3Frame, STREAM_ID).getFirst();
    assertThrows(Mcv3Exception.class, () -> TransportPages.usefulSymbols(mcv2Page));
    assertThrows(Mcv2Exception.class, () -> this.measureMcv2Page(mcv3Page));
  }

  @ParameterizedTest(name = "{0}")
  @ValueSource(strings = { Mcv3.NATIVE_OFF, Mcv3.NATIVE_AUTO })
  void shouldEncodeAFileEqualToMcv2ExceptForTheMagics(final String kernels) {
    this.installKernels(kernels);

    final Clip clip = this.createScenes(FILE_SIDE, FILE_SIDE, FILE_FRAMES, SCENE_PAN);
    final ByteArrayOutputStream mcv2Output = new ByteArrayOutputStream();
    final List<Long> mcv2Progress = new ArrayList<>();
    final Mcv2FileEncoder.Result mcv2Result = this.encodeFileWithMcv2(clip, mcv2Output, mcv2Progress);
    final ByteArrayOutputStream mcv3Output = new ByteArrayOutputStream();
    final List<Long> mcv3Progress = new ArrayList<>();
    final Mcv3FileEncoder.Result mcv3Result = this.encodeFileWithMcv3(clip, mcv3Output, mcv3Progress);
    assertEquals(mcv2Progress, mcv3Progress);

    final long expectedFrames = mcv2Result.getFrames();
    final long frames = mcv3Result.getFrames();
    assertEquals(expectedFrames, frames);

    final long expectedKeyframes = mcv2Result.getKeyframes();
    final long keyframes = mcv3Result.getKeyframes();
    assertEquals(expectedKeyframes, keyframes);

    final long expectedBytes = mcv2Result.getBytes();
    final long bytes = mcv3Result.getBytes();
    assertEquals(expectedBytes, bytes);

    final int expectedSize = mcv2Output.size();
    final int size = mcv3Output.size();
    assertEquals(expectedSize, size);

    final List<byte[]> mcv2Frames = Mcv3Fixtures.splitFrames(mcv2Output.toByteArray());
    final List<byte[]> mcv3Frames = Mcv3Fixtures.splitFrames(mcv3Output.toByteArray());
    this.assertSameFrames(mcv2Frames, mcv3Frames);
  }

  @Test
  void shouldStoreEveryStreamFixtureLikeMcv2ExceptForTheMagic() {
    final List<Path> streams = this.findStoredStreams();
    final boolean found = !streams.isEmpty();
    assertTrue(found);

    for (final Path stream : streams) {
      final Path relative = MCV3_FIXTURES.relativize(stream);
      final byte[] mcv2Archive = this.readFile(MCV2_FIXTURES.resolve(relative));
      final byte[] mcv3Archive = this.readFile(stream);
      final List<byte[]> mcv2Frames = Mcv3Fixtures.splitFrames(mcv2Archive);
      final List<byte[]> mcv3Frames = Mcv3Fixtures.splitFrames(mcv3Archive);
      this.assertSameFrames(mcv2Frames, mcv3Frames);
    }
  }

  @Test
  void shouldLoadBothNativeLibrariesSideBySide() {
    this.installKernels(Mcv3.NATIVE_AUTO);

    final Clip clip = this.createScenes(SCENE_WIDTH, SCENE_HEIGHT, SCENE_FRAMES, SCENE_PAN);
    final List<byte[]> mcv2Frames = this.encodeWithMcv2(clip, Mcv2.Settings.DEFAULT, NO_LIMITS);
    final List<byte[]> mcv3Frames = this.encodeWithMcv3(clip, Mcv3.Settings.DEFAULT, NO_LIMITS);
    this.assertSameFrames(mcv2Frames, mcv3Frames);

    final boolean nativesExpected = NativeTesting.areNativesExpected();
    final String mcv2Description = Mcv2.describeNatives();
    final boolean mcv2Native = mcv2Description.startsWith(NATIVE_DESCRIPTION_PREFIX);
    assertEquals(nativesExpected, mcv2Native, mcv2Description);

    final String mcv3Description = Mcv3.describeNatives();
    final boolean mcv3Native = mcv3Description.startsWith(NATIVE_DESCRIPTION_PREFIX);
    assertEquals(nativesExpected, mcv3Native, mcv3Description);
  }

  private void installKernels(final String mode) {
    Mcv2.installNatives(MCV2_NATIVES_FOLDER, mode);
    Mcv3.installNatives(NativeTesting.NATIVES_FOLDER, mode);
  }

  private List<Clip> createClips() {
    return List.of(
      this.createCrop(),
      this.createScenes(SCENE_WIDTH, SCENE_HEIGHT, SCENE_FRAMES, SCENE_PAN),
      this.createScenes(ODD_WIDTH, ODD_HEIGHT, ODD_FRAMES, ODD_PAN),
      this.createScenes(LONG_SIDE, LONG_SIDE, FRAMES_PAST_THE_KEYFRAME_INTERVAL, LONG_PAN)
    );
  }

  private Clip createCrop() {
    final byte[] source = Mcv3Fixtures.read(CROP_SOURCE_PATH);
    final int pictureBytes = CROP_WIDTH * CROP_HEIGHT * Mcv3Decoder.CHANNELS;
    final List<byte[]> pictures = new ArrayList<>();
    for (int index = 0; index < CROP_FRAMES; index++) {
      final byte[] picture = Arrays.copyOfRange(source, index * pictureBytes, (index + 1) * pictureBytes);
      pictures.add(picture);
    }

    return new Clip(pictures, CROP_WIDTH, CROP_HEIGHT);
  }

  private Clip createScenes(final int width, final int height, final int frames, final int pan) {
    final List<byte[]> pictures = new ArrayList<>();
    for (int index = 0; index < frames; index++) {
      final byte[] picture = Mcv3Pictures.scene(width, height, index, pan);
      pictures.add(picture);
    }

    return new Clip(pictures, width, height);
  }

  private List<byte[]> encodeWithMcv2(final Clip clip, final Mcv2.Settings settings, final FrameLimits limits) {
    final Mcv2 encoder = new Mcv2(settings, POOL, ENCODER_THREADS, Mcv2.Verification.VERIFIED);
    encoder.setFrameLimit(limits.keyframeBytes(), limits.predictedBytes());

    final List<byte[]> pictures = clip.pictures();
    final List<byte[]> frames = new ArrayList<>();
    for (int index = 0; index < pictures.size(); index++) {
      final byte[] frame = encoder.encode(pictures.get(index), clip.width(), clip.height(), index);
      frames.add(frame);
    }

    return frames;
  }

  private List<byte[]> encodeWithMcv3(final Clip clip, final Mcv3.Settings settings, final FrameLimits limits) {
    final Mcv3 encoder = new Mcv3(settings, POOL, ENCODER_THREADS, Mcv3.Verification.VERIFIED);
    encoder.setFrameLimit(limits.keyframeBytes(), limits.predictedBytes());

    final List<byte[]> pictures = clip.pictures();
    final List<byte[]> frames = new ArrayList<>();
    for (int index = 0; index < pictures.size(); index++) {
      final byte[] frame = encoder.encode(pictures.get(index), clip.width(), clip.height(), index);
      frames.add(frame);
    }

    return frames;
  }

  private List<byte[]> encodeEveryClipWithMcv3() {
    final List<byte[]> frames = new ArrayList<>();
    for (final Clip clip : this.createClips()) {
      for (final Profile profile : PROFILES) {
        final List<byte[]> clipFrames = this.encodeWithMcv3(clip, profile.mcv3(), NO_LIMITS);
        frames.addAll(clipFrames);
      }
    }

    return frames;
  }

  private void assertEveryProfileEqualToMcv2(final Clip clip) {
    for (final Profile profile : PROFILES) {
      final List<byte[]> mcv2Frames = this.encodeWithMcv2(clip, profile.mcv2(), NO_LIMITS);
      final List<byte[]> mcv3Frames = this.encodeWithMcv3(clip, profile.mcv3(), NO_LIMITS);
      this.assertSameFrames(mcv2Frames, mcv3Frames);
    }
  }

  private List<byte[]> assertLimitedLikeMcv2(final Clip clip, final FrameLimits limits) {
    final List<byte[]> mcv2Frames = this.encodeWithMcv2(clip, Mcv2.Settings.DEFAULT, limits);
    final List<byte[]> mcv3Frames = this.encodeWithMcv3(clip, Mcv3.Settings.DEFAULT, limits);
    this.assertSameFrames(mcv2Frames, mcv3Frames);

    final List<byte[]> unlimitedFrames = this.encodeWithMcv3(clip, Mcv3.Settings.DEFAULT, NO_LIMITS);
    final int unlimitedKeyframeBytes = unlimitedFrames.getFirst().length;
    final boolean limitBinds = unlimitedKeyframeBytes > limits.keyframeBytes();
    assertTrue(limitBinds, "The keyframe limit %s must bind!".formatted(limits.keyframeBytes()));

    return mcv3Frames;
  }

  private void assertSameFrames(final List<byte[]> mcv2Frames, final List<byte[]> mcv3Frames) {
    final int expectedCount = mcv2Frames.size();
    final int count = mcv3Frames.size();
    assertEquals(expectedCount, count);

    for (int index = 0; index < count; index++) {
      this.assertSameFrame(mcv2Frames.get(index), mcv3Frames.get(index), index);
    }
  }

  private void assertSameFrame(final byte[] mcv2Frame, final byte[] mcv3Frame, final int index) {
    final long mcv2Magic = Mcv3Decoder.readUnsignedInt(mcv2Frame, MAGIC_OFFSET);
    assertEquals(MCV2_FRAME_MAGIC, mcv2Magic);

    final long mcv3Magic = Mcv3Decoder.readUnsignedInt(mcv3Frame, MAGIC_OFFSET);
    assertEquals(MCV3_FRAME_MAGIC, mcv3Magic);

    final long version = Mcv3Decoder.readUnsignedInt(mcv3Frame, VERSION_OFFSET);
    assertEquals(FRAME_VERSION, version);

    final byte[] expected = this.rewriteFrameMagic(mcv2Frame);
    assertArrayEquals(expected, mcv3Frame, "Frame %s must equal the MCV2 frame!".formatted(index));
  }

  private byte[] rewriteFrameMagic(final byte[] mcv2Frame) {
    final byte[] frame = mcv2Frame.clone();
    Mcv3Decoder.putUnsignedInt(frame, MAGIC_OFFSET, MCV3_FRAME_MAGIC);

    return frame;
  }

  private void assertSamePictures(final List<byte[]> mcv2Frames, final List<byte[]> mcv3Frames) {
    final Mcv2Receiver mcv2Receiver = new Mcv2Receiver();
    final Mcv3Receiver mcv3Receiver = new Mcv3Receiver();
    for (int index = 0; index < mcv2Frames.size(); index++) {
      final byte[] expected = mcv2Receiver.accept(mcv2Frames.get(index));
      final byte[] picture = mcv3Receiver.accept(mcv3Frames.get(index));
      assertArrayEquals(expected, picture, "Picture %s must equal the MCV2 picture!".formatted(index));
    }
  }

  private int assertPagesEqualToMcv2(final byte[] mcv2Frame, final byte[] mcv3Frame) {
    final List<byte[]> mcv2Pages = this.makeMcv2Pages(mcv2Frame);
    final List<byte[]> mcv3Pages = TransportPages.makePages(mcv3Frame, STREAM_ID);
    final int expectedCount = mcv2Pages.size();
    final int count = mcv3Pages.size();
    assertEquals(expectedCount, count);

    for (int number = 0; number < count; number++) {
      this.assertPageEqualToMcv2(mcv2Pages.get(number), mcv3Pages.get(number), number);
    }

    return count;
  }

  private void assertPageEqualToMcv2(final byte[] mcv2Symbols, final byte[] mcv3Symbols, final int number) {
    final int expectedSymbolCount = mcv2Symbols.length;
    final int symbolCount = mcv3Symbols.length;
    assertEquals(expectedSymbolCount, symbolCount);

    final int byteCount = (symbolCount * MapAlphabet.SYMBOL_BITS) / Byte.SIZE;
    final byte[] mcv2Page = this.unpackMcv2Page(mcv2Symbols, byteCount);
    final byte[] mcv3Page = TransportPages.fromSymbols(mcv3Symbols, byteCount);
    final long mcv2Magic = Mcv3Decoder.readUnsignedInt(mcv2Page, MAGIC_OFFSET);
    assertEquals(MCV2_PAGE_MAGIC, mcv2Magic);

    final long mcv3Magic = Mcv3Decoder.readUnsignedInt(mcv3Page, MAGIC_OFFSET);
    assertEquals(MCV3_PAGE_MAGIC, mcv3Magic);

    final byte version = mcv3Page[VERSION_OFFSET];
    assertEquals(PAGE_VERSION, version);

    final byte[] expected = this.rewritePageMagics(mcv2Page, number);
    assertArrayEquals(expected, mcv3Page, "Page %s must equal the MCV2 page!".formatted(number));
  }

  private byte[] rewritePageMagics(final byte[] mcv2Page, final int number) {
    final byte[] page = mcv2Page.clone();
    Mcv3Decoder.putUnsignedInt(page, MAGIC_OFFSET, MCV3_PAGE_MAGIC);
    if (number == 0) {
      Mcv3Decoder.putUnsignedInt(page, TransportPages.HEADER_BYTES, MCV3_FRAME_MAGIC);
    }

    Mcv3Decoder.putUnsignedInt(page, CHECKSUM_OFFSET, 0);

    final CRC32 checksum = new CRC32();
    checksum.update(page);
    Mcv3Decoder.putUnsignedInt(page, CHECKSUM_OFFSET, checksum.getValue());

    return page;
  }

  private List<byte[]> makeMcv2Pages(final byte[] frame) {
    return me.brandonli.mcav.bukkit.media.mcv2.transport.TransportPages.makePages(frame, STREAM_ID); // fqn: TransportPages is imported from the MCV3 package
  }

  private byte[] unpackMcv2Page(final byte[] symbols, final int byteCount) {
    return me.brandonli.mcav.bukkit.media.mcv2.transport.TransportPages.fromSymbols(symbols, byteCount); // fqn: TransportPages is imported from the MCV3 package
  }

  private int measureMcv2Page(final byte[] symbols) {
    return me.brandonli.mcav.bukkit.media.mcv2.transport.TransportPages.usefulSymbols(symbols); // fqn: TransportPages is imported from the MCV3 package
  }

  private Set<Integer> findLeafModes(final List<byte[]> frames) {
    final Set<Integer> modes = new HashSet<>();
    for (final byte[] frame : frames) {
      final Mcv3Decoder.Frame parsed = Mcv3Decoder.parse(frame);
      for (int index = 0; index < parsed.getLeafCount(); index++) {
        final int mode = parsed.getLeaf(index).mode();
        modes.add(mode);
      }
    }

    return modes;
  }

  private Set<Mcv3FrameKind> findFrameKinds(final List<byte[]> frames) {
    final Set<Mcv3FrameKind> kinds = EnumSet.noneOf(Mcv3FrameKind.class);
    for (final byte[] frame : frames) {
      final Mcv3Decoder.Frame parsed = Mcv3Decoder.parse(frame);
      final Mcv3FrameKind kind = parsed.isKeyframe() ? Mcv3FrameKind.KEYFRAME : Mcv3FrameKind.PREDICTED;
      kinds.add(kind);
    }

    return kinds;
  }

  private Mcv2FileEncoder.Result encodeFileWithMcv2(final Clip clip, final ByteArrayOutputStream output, final List<Long> progress) {
    try (final Mcv2.Pool pool = new Mcv2.Pool(POOL_THREADS)) {
      final ClipReader reader = new ClipReader(clip.pictures());
      return Mcv2FileEncoder.encode(reader, clip.width(), clip.height(), Mcv2.Settings.DEFAULT, pool, output, progress::add);
    }
  }

  private Mcv3FileEncoder.Result encodeFileWithMcv3(final Clip clip, final ByteArrayOutputStream output, final List<Long> progress) {
    try (final Mcv3.Pool pool = new Mcv3.Pool(POOL_THREADS)) {
      final ClipReader reader = new ClipReader(clip.pictures());
      return Mcv3FileEncoder.encode(reader, clip.width(), clip.height(), Mcv3.Settings.DEFAULT, pool, output, progress::add);
    }
  }

  private List<Path> findStoredStreams() {
    try (final Stream<Path> files = Files.walk(MCV3_FIXTURES)) {
      return files
        .filter(path -> path.toString().endsWith(STREAM_SUFFIX))
        .sorted()
        .toList();
    } catch (final IOException exception) {
      final String message = "Fixtures %s could not be listed!".formatted(MCV3_FIXTURES);
      throw new UncheckedIOException(message, exception);
    }
  }

  private byte[] readFile(final Path path) {
    try {
      return Files.readAllBytes(path);
    } catch (final IOException exception) {
      final String message = "File %s could not be read!".formatted(path);
      throw new UncheckedIOException(message, exception);
    }
  }

  private record Clip(List<byte[]> pictures, int width, int height) {}

  private record FrameLimits(int keyframeBytes, int predictedBytes) {}

  private record Profile(Mcv2.Settings mcv2, Mcv3.Settings mcv3) {}

  private static final class ClipReader implements Mcv2FileEncoder.FrameReader, Mcv3FileEncoder.FrameReader {

    private final List<byte[]> pictures;
    private int next;

    ClipReader(final List<byte[]> pictures) {
      this.pictures = pictures;
      this.next = 0;
    }

    @Override
    public boolean read(final byte[] pictureBytes) {
      if (this.next == this.pictures.size()) {
        return false;
      }

      final byte[] picture = this.pictures.get(this.next);
      System.arraycopy(picture, 0, pictureBytes, 0, pictureBytes.length);
      this.next++;

      return true;
    }

    @Override
    public void close() {}
  }
}
