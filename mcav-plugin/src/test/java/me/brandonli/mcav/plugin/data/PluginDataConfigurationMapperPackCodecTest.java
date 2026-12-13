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
package me.brandonli.mcav.plugin.data;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.anyBoolean;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import java.io.File;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import me.brandonli.mcav.plugin.MCAVSandbox;
import me.brandonli.mcav.plugin.utils.IoUtils;
import me.brandonli.mcav.plugin.utils.PackCodec;
import org.bukkit.plugin.java.JavaPlugin;
import org.checkerframework.checker.nullness.qual.Nullable;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.junit.jupiter.params.provider.ValueSource;
import org.mockito.MockedStatic;
import org.mockito.Mockito;
import org.mockito.invocation.InvocationOnMock;

final class PluginDataConfigurationMapperPackCodecTest {

  private static final String CONFIGURATION_FILE_NAME = "config.yml";

  private static final String CODEC_CONFIGURATION = "mcv2:\n  pack:\n    codec: \"%s\"\n";

  private static final int DEFAULT_HTTP_PORT = 3000;

  @TempDir
  private Path folder;

  private MCAVSandbox plugin;

  private MockedStatic<JavaPlugin> javaPlugin;

  private PluginDataConfigurationMapper mapper;

  @BeforeEach
  void createMapper() {
    this.plugin = mock(MCAVSandbox.class);
    final File folderFile = this.folder.toFile();
    when(this.plugin.getDataFolder()).thenReturn(folderFile);
    this.javaPlugin = Mockito.mockStatic(JavaPlugin.class);
    this.javaPlugin.when(() -> JavaPlugin.getPlugin(MCAVSandbox.class)).thenReturn(this.plugin);
    this.mapper = new PluginDataConfigurationMapper(this.plugin);
  }

  @AfterEach
  void closeStaticMock() {
    this.javaPlugin.close();
  }

  @Test
  void shouldHostTheMcv2PackBeforeTheFileIsRead() {
    final PackCodec codec = this.mapper.getMcv2PackCodec();
    assertSame(PackCodec.MCV2, codec);
  }

  @Test
  void shouldHostTheMcv2PackWhenTheFileSetsNoCodec() throws IOException {
    this.writeConfiguration("mcv2:\n  pack:\n    hosting: website\n");
    this.mapper.deserialize();

    final PackCodec codec = this.mapper.getMcv2PackCodec();
    assertSame(PackCodec.MCV2, codec);
  }

  @Test
  void shouldHostTheMcv2PackWhenTheCodecHasNoValue() throws IOException {
    this.writeConfiguration("mcv2:\n  pack:\n    codec:\n");
    this.mapper.deserialize();

    final PackCodec codec = this.mapper.getMcv2PackCodec();
    assertSame(PackCodec.MCV2, codec);
  }

  @Test
  void shouldHostTheMcv2PackByDefaultInTheBundledConfiguration() {
    doAnswer(this::copyResource).when(this.plugin).saveResource(anyString(), anyBoolean());
    this.mapper.deserialize();

    final PackCodec codec = this.mapper.getMcv2PackCodec();
    assertSame(PackCodec.MCV2, codec);
  }

  @ParameterizedTest(name = "{0} is {1}")
  @CsvSource({ "mcv2, MCV2", "mcv3, MCV3", "MCV2, MCV2", "MCV3, MCV3", "Mcv3, MCV3", "' mcv3 ', MCV3", "' mcv2 ', MCV2" })
  void shouldReadTheCodecWhateverItsCaseAndPadding(final String value, final PackCodec expected) throws IOException {
    this.writeConfiguration(CODEC_CONFIGURATION.formatted(value));
    this.mapper.deserialize();

    final PackCodec codec = this.mapper.getMcv2PackCodec();
    assertSame(expected, codec);
  }

  @ParameterizedTest(name = "\"{0}\" fails")
  @ValueSource(strings = { "vp9", "mcv1", "mcv4", "mcv", "3", "", "mcv2 mcv3", "mcv3!" })
  void shouldFailInsteadOfHostingACodecThatIsNeitherMcv2NorMcv3(final String value) throws IOException {
    this.writeConfiguration(CODEC_CONFIGURATION.formatted(value));
    final UnreadableConfigurationException exception = assertThrows(UnreadableConfigurationException.class, this.mapper::deserialize);

    final String message = exception.getMessage();
    final String expected = "Setting mcv2.pack.codec is \"%s\", which is neither mcv2 nor mcv3!".formatted(value);
    assertEquals(expected, message);
  }

  @Test
  void shouldFailOnACodecThatIsNotAString() throws IOException {
    this.writeConfiguration("mcv2:\n  pack:\n    codec: [mcv3]\n");
    final UnreadableConfigurationException exception = assertThrows(UnreadableConfigurationException.class, this.mapper::deserialize);

    final String message = exception.getMessage();
    assertEquals("Setting mcv2.pack.codec is \"[mcv3]\", which is neither mcv2 nor mcv3!", message);
  }

  @Test
  void shouldKeepEverySettingWhenTheCodecIsUnknown() throws IOException {
    this.writeConfiguration("http-server:\n  port: 8080\nmcv2:\n  pack:\n    codec: mcv3\n");
    this.mapper.deserialize();
    this.writeConfiguration("http-server:\n  port: 9090\nmcv2:\n  pack:\n    codec: vp9\n");
    assertThrows(UnreadableConfigurationException.class, this.mapper::deserialize);

    final PackCodec codec = this.mapper.getMcv2PackCodec();
    assertSame(PackCodec.MCV3, codec);

    final int port = this.mapper.getHttpPort();
    assertEquals(8080, port);
  }

  @Test
  void shouldNotTouchTheOtherPackSettingsWhenTheCodecChooses() throws IOException {
    this.writeConfiguration(
      "mcv2:\n  pack:\n    codec: mcv3\n    hosting: website\n    http-host: pack.example.com\n    http-port: 25581\n"
    );
    this.mapper.deserialize();

    final PackCodec codec = this.mapper.getMcv2PackCodec();
    assertSame(PackCodec.MCV3, codec);

    final String host = this.mapper.getMcv2PackHttpHost();
    assertEquals("pack.example.com", host);

    final int port = this.mapper.getMcv2PackHttpPort();
    assertEquals(25581, port);

    final int httpPort = this.mapper.getHttpPort();
    assertEquals(DEFAULT_HTTP_PORT, httpPort);
  }

  private void writeConfiguration(final String yaml) throws IOException {
    final Path file = this.folder.resolve(CONFIGURATION_FILE_NAME);
    Files.writeString(file, yaml, StandardCharsets.UTF_8);
  }

  private @Nullable Object copyResource(final InvocationOnMock invocation) throws IOException {
    final String name = invocation.getArgument(0);
    final Path target = this.folder.resolve(name);
    try (final InputStream stream = IoUtils.getResourceAsStream(name)) {
      Files.copy(stream, target);
    }
    return null;
  }
}
