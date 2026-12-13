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

import me.brandonli.mcav.gradle.BuildMcv2Natives
import me.brandonli.mcav.gradle.BuildMcv3Natives
import me.brandonli.mcav.gradle.CatalogUtils
import me.brandonli.mcav.gradle.ClangFormat
import me.brandonli.mcav.gradle.DownloadToolArchive
import me.brandonli.mcav.gradle.HostPlatform
import me.brandonli.mcav.gradle.PythonEnvironment
import me.brandonli.mcav.gradle.Tools
import me.brandonli.mcav.gradle.libs

plugins {
    java
}

val zigTool: String = "zig"
val clangFormatTool: String = "clang-format"
val clangFormatAlias: String = "python-clang-format"

val zipExtension: String = ".zip"
val xzTarExtension: String = ".tar.xz"
val executableExtension: String = ".exe"
val zigDownloadUrl: String = "https://ziglang.org/download"
val zigOverrideChecksum: String = "ZIG override"

val nativeSourcePath: String = "src/main/native/mcv2"
val nativeSourcePattern: String = "*.cpp"
val zigToolsPath: String = "tools/zig"
val zigCachePath: String = "tools/zig/cache"
val generatedNativesPath: String = "generated/natives"
val kernelsTestSourcePath: String = "src/test/native/mcv2/kernels_test.cpp"
val kernelsTestPath: String = "tests/mcv2/kernels_test"

val nativeResourcesConfiguration: String = "mcv2NativeResources"
val directoryArtifactType: String = "directory"

val mcv3NativeSourcePath: String = "src/main/native/mcv3"
val mcv3ZigCachePath: String = "tools/zig/mcv3-cache"
val mcv3GeneratedNativesPath: String = "generated/mcv3-natives"
val mcv3KernelsTestSourcePath: String = "src/test/native/mcv3/kernels_test.cpp"
val mcv3KernelsTestPath: String = "tests/mcv3/kernels_test"

val mcv3NativeResourcesConfiguration: String = "mcv3NativeResources"

val linuxSystem: String = "linux"
val glibcTargetSuffix: String = "linux-gnu.2.28"
val kernelsTestFlags: List<String> = listOf(
    "-O1",
    "-std=c++17",
    "-ffp-contract=off",
    "-fwrapv",
    "-fno-strict-aliasing",
    "-Wall",
    "-Wextra",
    "-Werror"
)

val host: HostPlatform = HostPlatform.current()
val system: String = host.zigSystem
val architecture: String = host.architecture
val pinnedZigVersion: String = CatalogUtils.versionOf(libs, zigTool)
val zigFolder: String = "$zigTool-$architecture-$system-$pinnedZigVersion"
val archiveExtension: String = if (host.isWindows) zipExtension else xzTarExtension
val executableSuffix: String = if (host.isWindows) executableExtension else ""
val zigArchive: String = "$zigFolder$archiveExtension"
val zigPath: String = "$zigFolder/$zigTool$executableSuffix"
val zigChecksum: Provider<String> = Tools.pinnedSha256(project, zigTool, pinnedZigVersion, zigArchive)

val downloadZig: TaskProvider<DownloadToolArchive> = tasks.register<DownloadToolArchive>("downloadZig") {
    this.group = "build setup"
    this.description = "Downloads the pinned Zig and verifies its SHA-256"
    this.archiveUrl = "$zigDownloadUrl/$pinnedZigVersion/$zigArchive"
    this.sha256 = zigChecksum
    this.executablePath = zigPath
    this.installationDirectory = layout.buildDirectory.dir("$zigToolsPath/$pinnedZigVersion")
}

val selectedZig: Provider<RegularFile> = Tools.selectTool(project, zigTool, downloadZig.flatMap { it.installationDirectory.file(zigPath) })

val nativeSources: Directory = layout.projectDirectory.dir(nativeSourcePath)
val buildMcv2Natives: TaskProvider<BuildMcv2Natives> = tasks.register<BuildMcv2Natives>("buildMcv2Natives") {
    this.group = "build"
    this.description = "Compiles MCV2's six native libraries from source"
    this.sourcesDirectory = nativeSources
    this.zigExecutable = selectedZig
    this.zigVersion = pinnedZigVersion
    this.toolchainChecksum = Tools.toolOverride(project, zigTool).map { zigOverrideChecksum }.orElse(zigChecksum)
    this.outputDirectory = layout.buildDirectory.dir(generatedNativesPath)
    this.cacheDirectory = layout.buildDirectory.dir(zigCachePath)
    this.processCount = gradle.startParameter.maxWorkerCount
}

sourceSets.main {
    resources.srcDir(buildMcv2Natives)
}

val nativeResources: NamedDomainObjectProvider<Configuration> = configurations.register(nativeResourcesConfiguration) {
    isCanBeConsumed = true
    isCanBeResolved = false
}
artifacts.add(nativeResources.name, buildMcv2Natives.flatMap { it.outputDirectory }) {
    builtBy(buildMcv2Natives)
    type = directoryArtifactType
}

val pinnedClangFormatVersion: String = CatalogUtils.versionOf(libs, clangFormatAlias)
val pythonEnvironment: TaskProvider<PythonEnvironment> = rootProject.tasks.named<PythonEnvironment>(PythonEnvironment.TASK_NAME)
val installedClangFormat: Provider<RegularFile> = pythonEnvironment.flatMap { it.executable(clangFormatTool) }
val selectedClangFormat: Provider<RegularFile> = Tools.selectTool(project, clangFormatTool, installedClangFormat)
val formattedSources: ConfigurableFileTree = fileTree(nativeSources) { include(nativeSourcePattern) }

tasks.register<ClangFormat>("formatMcv2Natives") {
    this.group = "formatting"
    this.description = "Formats the MCV2 native sources with clang-format $pinnedClangFormatVersion"
    this.sources.from(formattedSources)
    this.clangFormat = selectedClangFormat
    this.clangFormatVersion = pinnedClangFormatVersion
    this.rewrite = true
}

val checkNativesFormat: TaskProvider<ClangFormat> = tasks.register<ClangFormat>("checkMcv2NativesFormat") {
    this.group = "verification"
    this.description = "Checks that the MCV2 native sources are formatted with clang-format $pinnedClangFormatVersion"
    this.sources.from(formattedSources)
    this.clangFormat = selectedClangFormat
    this.clangFormatVersion = pinnedClangFormatVersion
    this.rewrite = false
}

val kernelsLibraryPath: String = "mcav/mcv2/natives/linux-$architecture/libmcv2kernels.so"
val kernelsTestSource: RegularFile = layout.projectDirectory.file(kernelsTestSourcePath)
val kernelsTest: Provider<RegularFile> = layout.buildDirectory.file(kernelsTestPath)
val kernelsLibrary: Provider<RegularFile> = buildMcv2Natives.flatMap { it.outputDirectory.file(kernelsLibraryPath) }

val compileKernelsTest: TaskProvider<Exec> = tasks.register<Exec>("compileMcv2KernelsTest") {
    this.group = "build"
    this.description = "Compiles the MCV2 kernels' cross-level test against glibc 2.28"
    this.onlyIf { system == linuxSystem }
    this.inputs.file(selectedZig)
    this.inputs.file(kernelsTestSource)
    this.inputs.dir(nativeSources)
    this.outputs.file(kernelsTest)
    this.args("c++", "-target", "$architecture-$glibcTargetSuffix")
    this.args(kernelsTestFlags)
    this.args("-I${nativeSources.asFile.absolutePath}", kernelsTestSource.asFile.absolutePath)
    this.args("-o", kernelsTest.get().asFile.absolutePath, "-ldl")
    this.doFirst {
        this@register.executable(selectedZig.get().asFile.absolutePath)
    }
}

val checkKernels: TaskProvider<Exec> = tasks.register<Exec>("checkMcv2Kernels") {
    this.group = "verification"
    this.description = "Checks that every kernel level this CPU allows computes what the scalar level computes"
    this.onlyIf { system == linuxSystem }
    this.dependsOn(compileKernelsTest)
    this.inputs.file(kernelsLibrary)
    this.executable(kernelsTest.get().asFile.absolutePath)
    this.doFirst {
        this@register.args(kernelsLibrary.get().asFile.absolutePath)
    }
}

val mcv3NativeSources: Directory = layout.projectDirectory.dir(mcv3NativeSourcePath)
val buildMcv3Natives: TaskProvider<BuildMcv3Natives> = tasks.register<BuildMcv3Natives>("buildMcv3Natives") {
    this.group = "build"
    this.description = "Compiles MCV3's six native libraries from source"
    this.sourcesDirectory = mcv3NativeSources
    this.zigExecutable = selectedZig
    this.zigVersion = pinnedZigVersion
    this.toolchainChecksum = Tools.toolOverride(project, zigTool).map { zigOverrideChecksum }.orElse(zigChecksum)
    this.outputDirectory = layout.buildDirectory.dir(mcv3GeneratedNativesPath)
    this.cacheDirectory = layout.buildDirectory.dir(mcv3ZigCachePath)
    this.processCount = gradle.startParameter.maxWorkerCount
}

sourceSets.main {
    resources.srcDir(buildMcv3Natives)
}

val mcv3NativeResources: NamedDomainObjectProvider<Configuration> = configurations.register(mcv3NativeResourcesConfiguration) {
    isCanBeConsumed = true
    isCanBeResolved = false
}
artifacts.add(mcv3NativeResources.name, buildMcv3Natives.flatMap { it.outputDirectory }) {
    builtBy(buildMcv3Natives)
    type = directoryArtifactType
}

val mcv3FormattedSources: ConfigurableFileTree = fileTree(mcv3NativeSources) { include(nativeSourcePattern) }

tasks.register<ClangFormat>("formatMcv3Natives") {
    this.group = "formatting"
    this.description = "Formats the MCV3 native sources with clang-format $pinnedClangFormatVersion"
    this.sources.from(mcv3FormattedSources)
    this.clangFormat = selectedClangFormat
    this.clangFormatVersion = pinnedClangFormatVersion
    this.rewrite = true
}

val checkMcv3NativesFormat: TaskProvider<ClangFormat> = tasks.register<ClangFormat>("checkMcv3NativesFormat") {
    this.group = "verification"
    this.description = "Checks that the MCV3 native sources are formatted with clang-format $pinnedClangFormatVersion"
    this.sources.from(mcv3FormattedSources)
    this.clangFormat = selectedClangFormat
    this.clangFormatVersion = pinnedClangFormatVersion
    this.rewrite = false
}

val mcv3KernelsLibraryPath: String = "mcav/mcv3/natives/linux-$architecture/libmcv3kernels.so"
val mcv3KernelsTestSource: RegularFile = layout.projectDirectory.file(mcv3KernelsTestSourcePath)
val mcv3KernelsTest: Provider<RegularFile> = layout.buildDirectory.file(mcv3KernelsTestPath)
val mcv3KernelsLibrary: Provider<RegularFile> = buildMcv3Natives.flatMap { it.outputDirectory.file(mcv3KernelsLibraryPath) }

val compileMcv3KernelsTest: TaskProvider<Exec> = tasks.register<Exec>("compileMcv3KernelsTest") {
    this.group = "build"
    this.description = "Compiles the MCV3 kernels' cross-level test against glibc 2.28"
    this.onlyIf { system == linuxSystem }
    this.inputs.file(selectedZig)
    this.inputs.file(mcv3KernelsTestSource)
    this.inputs.dir(mcv3NativeSources)
    this.outputs.file(mcv3KernelsTest)
    this.args("c++", "-target", "$architecture-$glibcTargetSuffix")
    this.args(kernelsTestFlags)
    this.args("-I${mcv3NativeSources.asFile.absolutePath}", mcv3KernelsTestSource.asFile.absolutePath)
    this.args("-o", mcv3KernelsTest.get().asFile.absolutePath, "-ldl")
    this.doFirst {
        this@register.executable(selectedZig.get().asFile.absolutePath)
    }
}

val checkMcv3Kernels: TaskProvider<Exec> = tasks.register<Exec>("checkMcv3Kernels") {
    this.group = "verification"
    this.description = "Checks that every kernel level this CPU allows computes what the scalar level computes"
    this.onlyIf { system == linuxSystem }
    this.dependsOn(compileMcv3KernelsTest)
    this.inputs.file(mcv3KernelsLibrary)
    this.executable(mcv3KernelsTest.get().asFile.absolutePath)
    this.doFirst {
        this@register.args(mcv3KernelsLibrary.get().asFile.absolutePath)
    }
}

tasks.named("check") {
    this.dependsOn(checkNativesFormat, checkKernels, checkMcv3NativesFormat, checkMcv3Kernels)
}
