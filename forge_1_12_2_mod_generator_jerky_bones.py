#!/usr/bin/env python3
"""
Minecraft Forge 1.12.2 Mod Project Generator: Jerky and Bones (jerkyandbones)
=============================================================================
Generates a complete, ready-to-compile Minecraft Forge 1.12.2 mod project
with the following features:
  1. Removes normal Skeletons (EntitySkeleton) and Strays (EntityStray) from
     natural biome spawns, mob spawners, and world joins (Wither Skeletons remain).
  2. Gives Zombies (normal Zombies, Zombie Villagers, and Husks; excluding
     Nether Zombie Pigmen) a 5% chance to drop 1 Bone on death.
  3. Adds a Rotten Flesh Bundle crafted from 9 Rotten Flesh in a 3x3 grid
     (plus an optional shapeless unpack recipe back into 9 Rotten Flesh).
  4. Smelting 1 Rotten Flesh Bundle in a furnace produces 1 Beef Jerky.
  5. Beef Jerky matches vanilla Cooked Porkchop stats:
     - 8 hunger points (4 full drumsticks)
     - 0.8F saturation modifier (12.8 saturation)
     - Feedable to wolves (isWolfFood = true)
  6. Generates genuine 16x16 pixel-art PNG textures using only Python's
     standard library (no Pillow/third-party packages required).

Usage:
    python generate_jerkyandbones_mod.py
    python generate_jerkyandbones_mod.py --output ./my-custom-folder
"""

import argparse
import os
import struct
import sys
import zlib
from pathlib import Path
from typing import Dict, List, Tuple


# =============================================================================
# PNG Texture Generator (Pure Python Standard Library)
# =============================================================================

RGBA = Tuple[int, int, int, int]


def _make_png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    """Packs a single PNG chunk with length prefix and CRC32 checksum."""
    crc = zlib.crc32(chunk_type + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + chunk_type + data + struct.pack(">I", crc)


def render_pixel_art_png(
    grid: List[str], palette: Dict[str, RGBA]
) -> bytes:
    """
    Converts a 16x16 ASCII pixel art grid and RGBA palette into valid PNG bytes.
    Raises ValueError if dimensions or palette keys are invalid.
    """
    height = len(grid)
    if height == 0:
        raise ValueError("Pixel grid cannot be empty.")

    width = len(grid[0])
    raw_scanlines = bytearray()

    for row_idx, row in enumerate(grid):
        if len(row) != width:
            raise ValueError(
                f"Row {row_idx} has length {len(row)}, expected {width}."
            )
        # Filter type 0 (None) for each scanline
        raw_scanlines.append(0)
        for ch in row:
            if ch not in palette:
                raise ValueError(f"Unknown palette character '{ch}' at row {row_idx}.")
            r, g, b, a = palette[ch]
            raw_scanlines.extend((r, g, b, a))

    signature = b"\x89PNG\r\n\x1a\n"
    # 8-bit depth, color type 6 (Truecolour with alpha / RGBA)
    ihdr_data = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    ihdr = _make_png_chunk(b"IHDR", ihdr_data)
    idat = _make_png_chunk(b"IDAT", zlib.compress(bytes(raw_scanlines), level=9))
    iend = _make_png_chunk(b"IEND", b"")

    return signature + ihdr + idat + iend


# 16x16 Rotten Flesh Bundle: reddish-brown & green-tinged meat wrapped with twine
ROTTEN_FLESH_BUNDLE_PALETTE: Dict[str, RGBA] = {
    ".": (0, 0, 0, 0),          # Transparent
    "o": (52, 24, 18, 255),     # Dark outline
    "d": (110, 44, 28, 255),    # Dark rotten meat
    "m": (148, 66, 40, 255),    # Mid rotten meat
    "l": (176, 88, 54, 255),    # Highlighted meat
    "g": (108, 128, 56, 255),   # Moldy green rot spot
    "G": (82, 102, 42, 255),    # Dark green rot spot
    "t": (198, 168, 114, 255),  # Twine rope highlight
    "T": (152, 122, 74, 255),   # Twine rope shadow
}

ROTTEN_FLESH_BUNDLE_GRID: List[str] = [
    "................",
    "......oooo......",
    "....oommlmoo....",
    "...omlmmgmmmo...",
    "..ommmdmGGmmmo..",
    "..ootTTTTTTtoo..",
    "..oTttmllmmtTo..",
    ".ommTtmdddmTddo.",
    ".omlTttTTttTmdo.",
    ".omgTtmllmmTmdo.",
    ".omGTtmmmmgTddo.",
    "..ooTTTTTTTToo..",
    "..omdmmmdmmdmo..",
    "...oodmmdmdoo...",
    ".....oooooo.....",
    "................",
]

# 16x16 Beef Jerky: rich smoked dark-mahogany cured meat strips
BEEF_JERKY_PALETTE: Dict[str, RGBA] = {
    ".": (0, 0, 0, 0),          # Transparent
    "o": (44, 18, 14, 255),     # Deep outline
    "d": (92, 34, 24, 255),     # Smoked dark edge
    "m": (132, 48, 32, 255),    # Rich jerky body
    "l": (164, 68, 44, 255),    # Warm jerky highlight
    "f": (196, 120, 82, 255),   # Marbled fat / sheen fleck
}

BEEF_JERKY_GRID: List[str] = [
    "................",
    ".........oooo...",
    "........omllmo..",
    ".......omlfmdo..",
    "......omlmmddo..",
    ".....omlmmdoo...",
    "....omlmmddo....",
    "...omlfmmddo....",
    "..omlmmddoo.....",
    "..omlmddoo......",
    ".omlmmddo.......",
    ".omfmddo........",
    ".ommddo.........",
    "..oddo..........",
    "...oo...........",
    "................",
]


# =============================================================================
# Forge 1.12.2 Project File Templates
# =============================================================================

BUILD_GRADLE = r"""buildscript {
    repositories {
        maven { url = 'https://maven.minecraftforge.net' }
        mavenCentral()
    }
    dependencies {
        // ForgeGradle 5.1 supports Minecraft 1.12.2 with Gradle 7.6.x + Java 8
        classpath 'net.minecraftforge.gradle:ForgeGradle:5.1.+'
    }
}

apply plugin: 'net.minecraftforge.gradle'
apply plugin: 'eclipse'
apply plugin: 'maven-publish'

version = '1.0.0'
group = 'com.jerkyandbones'
archivesBaseName = 'jerkyandbones-1.12.2'

java.toolchain.languageVersion = JavaLanguageVersion.of(8)
sourceCompatibility = targetCompatibility = compileJava.sourceCompatibility = compileJava.targetCompatibility = '1.8'

minecraft {
    // Official Forge 1.12.2 stable_39 mappings (uses Item#setTranslationKey)
    mappings channel: 'stable', version: '39-1.12'

    runs {
        client {
            workingDirectory project.file('run')
            property 'forge.logging.markers', 'SCAN,REGISTRIES,REGISTRYDUMP'
            property 'forge.logging.console.level', 'debug'
            mods {
                jerkyandbones {
                    source sourceSets.main
                }
            }
        }

        server {
            workingDirectory project.file('run')
            property 'forge.logging.markers', 'SCAN,REGISTRIES,REGISTRYDUMP'
            property 'forge.logging.console.level', 'debug'
            mods {
                jerkyandbones {
                    source sourceSets.main
                }
            }
        }
    }
}

dependencies {
    minecraft 'net.minecraftforge:forge:1.12.2-14.23.5.2860'
}

processResources {
    inputs.property "version", project.version
    inputs.property "mcversion", "1.12.2"

    filesMatching("mcmod.info") {
        expand "version": project.version, "mcversion": "1.12.2"
    }
}

jar {
    manifest {
        attributes([
            "Specification-Title"     : "jerkyandbones",
            "Specification-Vendor"    : "jerkyandbones",
            "Specification-Version"   : "1",
            "Implementation-Title"    : project.name,
            "Implementation-Version"  : "${version}",
            "Implementation-Vendor"   : "jerkyandbones",
            "Implementation-Timestamp": new Date().format("yyyy-MM-dd'T'HH:mm:ssZ")
        ])
    }
}

jar.finalizedBy('reobfJar')
"""

SETTINGS_GRADLE = """rootProject.name = 'jerkyandbones'
"""

GRADLE_PROPERTIES = """org.gradle.jvmargs=-Xmx2G
org.gradle.daemon=false
"""

GRADLE_WRAPPER_PROPERTIES = """distributionBase=GRADLE_USER_HOME
distributionPath=wrapper/dists
distributionUrl=https\\://services.gradle.org/distributions/gradle-7.6.4-bin.zip
zipStoreBase=GRADLE_USER_HOME
zipStorePath=wrapper/dists
"""

MCMOD_INFO = """[
{
  "modid": "jerkyandbones",
  "name": "Jerky and Bones",
  "description": "Removes Skeletons and Strays, gives Zombies a 5% chance to drop Bones, and lets you bundle 9 Rotten Flesh and smelt it into Beef Jerky (same food value as Cooked Porkchop).",
  "version": "${version}",
  "mcversion": "${mcversion}",
  "url": "",
  "updateUrl": "",
  "authorList": ["CustomMod"],
  "credits": "",
  "logoFile": "",
  "screenshots": [],
  "dependencies": []
}
]
"""

LANG_EN_US = """item.jerkyandbones.rotten_flesh_bundle.name=Rotten Flesh Bundle
item.jerkyandbones.beef_jerky.name=Beef Jerky
"""

RECIPE_BUNDLE_JSON = """{
  "type": "minecraft:crafting_shaped",
  "pattern": [
    "RRR",
    "RRR",
    "RRR"
  ],
  "key": {
    "R": {
      "item": "minecraft:rotten_flesh"
    }
  },
  "result": {
    "item": "jerkyandbones:rotten_flesh_bundle",
    "count": 1
  }
}
"""

RECIPE_UNPACK_BUNDLE_JSON = """{
  "type": "minecraft:crafting_shapeless",
  "ingredients": [
    {
      "item": "jerkyandbones:rotten_flesh_bundle"
    }
  ],
  "result": {
    "item": "minecraft:rotten_flesh",
    "count": 9
  }
}
"""

MODEL_BUNDLE_JSON = """{
  "parent": "item/generated",
  "textures": {
    "layer0": "jerkyandbones:items/rotten_flesh_bundle"
  }
}
"""

MODEL_JERKY_JSON = """{
  "parent": "item/generated",
  "textures": {
    "layer0": "jerkyandbones:items/beef_jerky"
  }
}
"""

# Main Forge 1.12.2 mod source file
MAIN_JAVA = r"""package com.jerkyandbones;

import net.minecraft.creativetab.CreativeTabs;
import net.minecraft.entity.Entity;
import net.minecraft.entity.EntityLivingBase;
import net.minecraft.entity.EnumCreatureType;
import net.minecraft.entity.item.EntityItem;
import net.minecraft.entity.monster.EntityPigZombie;
import net.minecraft.entity.monster.EntitySkeleton;
import net.minecraft.entity.monster.EntityStray;
import net.minecraft.entity.monster.EntityZombie;
import net.minecraft.init.Items;
import net.minecraft.item.Item;
import net.minecraft.item.ItemFood;
import net.minecraft.item.ItemStack;
import net.minecraft.world.biome.Biome;
import net.minecraftforge.event.RegistryEvent;
import net.minecraftforge.event.entity.EntityJoinWorldEvent;
import net.minecraftforge.event.entity.living.LivingDropsEvent;
import net.minecraftforge.event.entity.living.LivingSpawnEvent;
import net.minecraftforge.fml.common.Mod;
import net.minecraftforge.fml.common.event.FMLInitializationEvent;
import net.minecraftforge.fml.common.event.FMLPostInitializationEvent;
import net.minecraftforge.fml.common.event.FMLPreInitializationEvent;
import net.minecraftforge.fml.common.eventhandler.Event;
import net.minecraftforge.fml.common.eventhandler.SubscribeEvent;
import net.minecraftforge.fml.common.registry.ForgeRegistries;
import net.minecraftforge.fml.common.registry.GameRegistry;
import org.apache.logging.log4j.Logger;

import java.util.Iterator;
import java.util.List;

/**
 * Jerky and Bones - Minecraft Forge 1.12.2 Mod
 *
 * Features:
 * 1. Completely removes normal Skeletons and Strays (keeps Wither Skeletons).
 * 2. Zombies (normal Zombies, Husks, Zombie Villagers; not Zombie Pigmen) have
 *    a 5% chance to drop 1 Bone upon death.
 * 3. Adds Rotten Flesh Bundle (crafted from 9 Rotten Flesh in a 3x3 grid).
 * 4. Smelting 1 Rotten Flesh Bundle in a furnace yields 1 Beef Jerky.
 * 5. Beef Jerky restores 8 hunger (4 shanks) and 12.8 saturation (0.8F modifier),
 *    identical to vanilla Cooked Porkchop, and can be fed to wolves.
 */
@Mod(
        modid = JerkyAndBonesMod.MODID,
        name = JerkyAndBonesMod.NAME,
        version = JerkyAndBonesMod.VERSION,
        acceptedMinecraftVersions = "[1.12.2]"
)
public class JerkyAndBonesMod {

    public static final String MODID = "jerkyandbones";
    public static final String NAME = "Jerky and Bones";
    public static final String VERSION = "1.0.0";

    /** Exact 5% probability for zombies to drop a bone on death. */
    private static final float ZOMBIE_BONE_DROP_CHANCE = 0.05F;

    /** Vanilla Cooked Porkchop food stats: 8 hunger, 0.8F saturation modifier (12.8 saturation), wolf food. */
    private static final int BEEF_JERKY_HUNGER = 8;
    private static final float BEEF_JERKY_SATURATION_MOD = 0.8F;
    private static final boolean BEEF_JERKY_WOLF_FOOD = true;

    /** Furnace smelting XP reward (matches raw porkchop -> cooked porkchop). */
    private static final float BEEF_JERKY_SMELT_XP = 0.35F;

    public static Logger logger;

    public static Item ROTTEN_FLESH_BUNDLE;
    public static Item BEEF_JERKY;

    @Mod.EventHandler
    public void preInit(FMLPreInitializationEvent event) {
        logger = event.getModLog();
        logger.info("Initializing {} v{}", NAME, VERSION);
    }

    @Mod.EventHandler
    public void init(FMLInitializationEvent event) {
        // Register furnace recipe: 1 Rotten Flesh Bundle -> 1 Beef Jerky
        if (ROTTEN_FLESH_BUNDLE != null && BEEF_JERKY != null) {
            GameRegistry.addSmelting(
                    ROTTEN_FLESH_BUNDLE,
                    new ItemStack(BEEF_JERKY, 1),
                    BEEF_JERKY_SMELT_XP
            );
            logger.info("Registered furnace smelting recipe: Rotten Flesh Bundle -> Beef Jerky");
        } else {
            logger.error("Failed to register smelting recipe because mod items were not initialized.");
        }
    }

    @Mod.EventHandler
    public void postInit(FMLPostInitializationEvent event) {
        // Strip normal Skeletons and Strays from all biome monster spawn lists
        // so the game does not waste natural spawn attempts on blocked mobs.
        int removedEntries = 0;
        for (Biome biome : ForgeRegistries.BIOMES.getValuesCollection()) {
            if (biome == null) {
                continue;
            }
            List<Biome.SpawnListEntry> monsterSpawns = biome.getSpawnableList(EnumCreatureType.MONSTER);
            if (monsterSpawns == null) {
                continue;
            }
            Iterator<Biome.SpawnListEntry> iterator = monsterSpawns.iterator();
            while (iterator.hasNext()) {
                Biome.SpawnListEntry entry = iterator.next();
                if (entry != null && (entry.entityClass == EntitySkeleton.class || entry.entityClass == EntityStray.class)) {
                    iterator.remove();
                    removedEntries++;
                }
            }
        }
        logger.info("Removed {} Skeleton/Stray biome spawn entries (Wither Skeletons untouched).", removedEntries);
    }

    /**
     * Checks whether an entity is a normal Skeleton or a Stray (cold skeleton).
     * Intentionally checks exact classes so EntityWitherSkeleton is preserved.
     */
    public static boolean isBlockedSkeleton(Entity entity) {
        if (entity == null) {
            return false;
        }
        Class<? extends Entity> entityClass = entity.getClass();
        return entityClass == EntitySkeleton.class || entityClass == EntityStray.class;
    }

    /**
     * Common event bus subscriber for item registration, spawn blocking, and zombie bone drops.
     */
    @Mod.EventBusSubscriber(modid = JerkyAndBonesMod.MODID)
    public static class CommonEvents {

        @SubscribeEvent
        public static void onRegisterItems(RegistryEvent.Register<Item> event) {
            ROTTEN_FLESH_BUNDLE = new Item()
                    .setRegistryName(MODID, "rotten_flesh_bundle")
                    .setTranslationKey(MODID + ".rotten_flesh_bundle")
                    .setCreativeTab(CreativeTabs.MISC)
                    .setMaxStackSize(64);

            BEEF_JERKY = new ItemFood(BEEF_JERKY_HUNGER, BEEF_JERKY_SATURATION_MOD, BEEF_JERKY_WOLF_FOOD)
                    .setRegistryName(MODID, "beef_jerky")
                    .setTranslationKey(MODID + ".beef_jerky")
                    .setCreativeTab(CreativeTabs.FOOD)
                    .setMaxStackSize(64);

            event.getRegistry().registerAll(ROTTEN_FLESH_BUNDLE, BEEF_JERKY);
        }

        /**
         * Blocks natural spawns and mob spawner spawns for Skeletons and Strays.
         */
        @SubscribeEvent
        public static void onCheckSpawn(LivingSpawnEvent.CheckSpawn event) {
            if (isBlockedSkeleton(event.getEntity())) {
                event.setResult(Event.Result.DENY);
            }
        }

        /**
         * Cancels special spawns (e.g., skeleton trap horsemen / spider jockey riders).
         */
        @SubscribeEvent
        public static void onSpecialSpawn(LivingSpawnEvent.SpecialSpawn event) {
            if (isBlockedSkeleton(event.getEntity())) {
                event.setCanceled(true);
            }
        }

        /**
         * Safety net: prevents any Skeleton or Stray from entering the world
         * (covers structures, commands, spawn eggs, or previously saved chunks).
         */
        @SubscribeEvent
        public static void onEntityJoinWorld(EntityJoinWorldEvent event) {
            if (event.getWorld() != null && !event.getWorld().isRemote && isBlockedSkeleton(event.getEntity())) {
                event.getEntity().setDead();
                event.setCanceled(true);
            }
        }

        /**
         * Gives Zombies a 5% chance to drop 1 Bone when killed.
         * Covers normal Zombies, Husks, and Zombie Villagers; excludes Zombie Pigmen.
         */
        @SubscribeEvent
        public static void onLivingDrops(LivingDropsEvent event) {
            EntityLivingBase entity = event.getEntityLiving();
            if (entity == null || entity.world == null || entity.world.isRemote) {
                return;
            }

            if (entity instanceof EntityZombie && !(entity instanceof EntityPigZombie)) {
                if (entity.world.rand.nextFloat() < ZOMBIE_BONE_DROP_CHANCE) {
                    EntityItem boneDrop = new EntityItem(
                            entity.world,
                            entity.posX,
                            entity.posY + 0.5D,
                            entity.posZ,
                            new ItemStack(Items.BONE, 1)
                    );
                    event.getDrops().add(boneDrop);
                }
            }
        }
    }
}
"""

# Dedicated client-only model registration class so servers never load client classes
CLIENT_MODEL_HANDLER_JAVA = r"""package com.jerkyandbones;

import net.minecraft.client.renderer.block.model.ModelResourceLocation;
import net.minecraft.item.Item;
import net.minecraftforge.client.event.ModelRegistryEvent;
import net.minecraftforge.client.model.ModelLoader;
import net.minecraftforge.fml.common.Mod;
import net.minecraftforge.fml.common.eventhandler.SubscribeEvent;
import net.minecraftforge.fml.relauncher.Side;

/**
 * Client-only event subscriber for registering 2D item textures/models.
 * Isolated in a Side.CLIENT class to guarantee dedicated server compatibility.
 */
@Mod.EventBusSubscriber(modid = JerkyAndBonesMod.MODID, value = Side.CLIENT)
public class ClientModelHandler {

    @SubscribeEvent
    public static void onModelRegister(ModelRegistryEvent event) {
        registerItemModel(JerkyAndBonesMod.ROTTEN_FLESH_BUNDLE);
        registerItemModel(JerkyAndBonesMod.BEEF_JERKY);
    }

    private static void registerItemModel(Item item) {
        if (item != null && item.getRegistryName() != null) {
            ModelLoader.setCustomModelResourceLocation(
                    item,
                    0,
                    new ModelResourceLocation(item.getRegistryName(), "inventory")
            );
        }
    }
}
"""

GITHUB_WORKFLOW_YML = """name: Build Forge 1.12.2 Mod

on:
  push:
  workflow_dispatch:

jobs:
  build:
    runs-on: ubuntu-latest

    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Set up Java 8 (Temurin)
        uses: actions/setup-java@v4
        with:
          java-version: '8'
          distribution: 'temurin'

      - name: Set up Gradle 7.6.4
        uses: gradle/actions/setup-gradle@v4
        with:
          gradle-version: '7.6.4'

      - name: Build and reobfuscate mod JAR
        run: gradle build --no-daemon

      - name: Upload compiled mod JAR
        uses: actions/upload-artifact@v4
        with:
          name: jerkyandbones-1.12.2-mod
          path: build/libs/jerkyandbones-1.12.2-*.jar
          if-no-files-found: error
"""

README_MD = """# Jerky and Bones (Minecraft Forge 1.12.2)

## Features
- **No Skeletons or Strays**: Removes normal Skeletons (`EntitySkeleton`) and Strays (`EntityStray`) from biome spawns, mob spawners, traps, and world joins. Wither Skeletons remain unaffected.
- **Zombie Bone Drops**: Zombies (including Zombie Villagers and Husks, excluding Zombie Pigmen) have a **5% chance** to drop 1 Bone on death.
- **Rotten Flesh Bundle**: Craft 9 Rotten Flesh in a 3x3 crafting grid into 1 Rotten Flesh Bundle (can also be unpacked back into 9 Rotten Flesh).
- **Beef Jerky**: Smelt 1 Rotten Flesh Bundle in a furnace to get 1 Beef Jerky. Restores **8 hunger (4 shanks)** and **12.8 saturation** (identical to Cooked Porkchop), and can be fed to wolves.

## How to Build the `.jar` Mod File

### Prerequisites
1. **Java 8 JDK (JDK 1.8)** — e.g. Eclipse Temurin 8 (required by Minecraft 1.12.2 & ForgeGradle 5.1).
2. **Gradle 7.6.4** OR the **Official Forge 1.12.2 MDK** (`gradlew` wrapper).

### Option A: Using Gradle 7.6.4 Directly
```bash
cd jerkyandbones-1.12.2
gradle build
```

### Option B: Using the Official Forge 1.12.2 MDK Wrapper
1. Download the Forge **1.12.2 - 14.23.5.2860 MDK** from `files.minecraftforge.net`.
2. Copy `gradlew`, `gradlew.bat`, and `gradle/wrapper/gradle-wrapper.jar` from the MDK into this project folder (keep this project's `build.gradle`, `src/`, and `gradle/wrapper/gradle-wrapper.properties`).
3. Run:
   - Windows: `gradlew.bat build`
   - macOS / Linux: `./gradlew build`

### Installing the Compiled Mod
Once built, copy:
`build/libs/jerkyandbones-1.12.2-1.0.0.jar`
into your Minecraft 1.12.2 `.minecraft/mods/` folder (running Forge 1.12.2-14.23.5.2860).
"""


# =============================================================================
# File Writer & CLI Entry Point
# =============================================================================

def write_text_file(path: Path, content: str) -> None:
    """Creates parent directories and writes UTF-8 text content with LF endings."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")


def write_binary_file(path: Path, data: bytes) -> None:
    """Creates parent directories and writes raw binary content."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def generate_project(output_dir: Path) -> None:
    """Generates the entire Forge 1.12.2 mod project inside output_dir."""
    text_files: Dict[str, str] = {
        ".github/workflows/build.yml": GITHUB_WORKFLOW_YML,
        "build.gradle": BUILD_GRADLE,
        "settings.gradle": SETTINGS_GRADLE,
        "gradle.properties": GRADLE_PROPERTIES,
        "gradle/wrapper/gradle-wrapper.properties": GRADLE_WRAPPER_PROPERTIES,
        "README.md": README_MD,
        "src/main/java/com/jerkyandbones/JerkyAndBonesMod.java": MAIN_JAVA,
        "src/main/java/com/jerkyandbones/ClientModelHandler.java": CLIENT_MODEL_HANDLER_JAVA,
        "src/main/resources/mcmod.info": MCMOD_INFO,
        "src/main/resources/assets/jerkyandbones/lang/en_us.lang": LANG_EN_US,
        "src/main/resources/assets/jerkyandbones/recipes/rotten_flesh_bundle.json": RECIPE_BUNDLE_JSON,
        "src/main/resources/assets/jerkyandbones/recipes/rotten_flesh_from_bundle.json": RECIPE_UNPACK_BUNDLE_JSON,
        "src/main/resources/assets/jerkyandbones/models/item/rotten_flesh_bundle.json": MODEL_BUNDLE_JSON,
        "src/main/resources/assets/jerkyandbones/models/item/beef_jerky.json": MODEL_JERKY_JSON,
    }

    binary_files: Dict[str, bytes] = {
        "src/main/resources/assets/jerkyandbones/textures/items/rotten_flesh_bundle.png": render_pixel_art_png(
            ROTTEN_FLESH_BUNDLE_GRID, ROTTEN_FLESH_BUNDLE_PALETTE
        ),
        "src/main/resources/assets/jerkyandbones/textures/items/beef_jerky.png": render_pixel_art_png(
            BEEF_JERKY_GRID, BEEF_JERKY_PALETTE
        ),
    }

    for rel_path, content in text_files.items():
        full_path = output_dir / rel_path
        write_text_file(full_path, content)
        print(f"  [created] {full_path}")

    for rel_path, data in binary_files.items():
        full_path = output_dir / rel_path
        write_binary_file(full_path, data)
        print(f"  [created] {full_path} ({len(data)} bytes PNG)")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate the Jerky & Bones Minecraft Forge 1.12.2 mod project."
    )
    parser.add_argument(
        "-o",
        "--output",
        default="jerkyandbones-1.12.2",
        help="Target output directory (default: ./jerkyandbones-1.12.2)",
    )
    args = parser.parse_args()
    output_dir = Path(args.output).resolve()

    try:
        print(f"Generating Minecraft Forge 1.12.2 mod project in: {output_dir}")
        generate_project(output_dir)
        print("\nDone! Next steps to get your compiled .jar:")
        print("  Option 1 (Cloud build on GitHub - no Java/Gradle needed):")
        print(f"    1. Upload the contents of \"{output_dir}\" to a GitHub repository.")
        print("    2. Open the repository's Actions tab and wait ~2 minutes for 'Build Forge 1.12.2 Mod' to finish.")
        print("    3. Download the 'jerkyandbones-1.12.2-mod' artifact (.zip containing the .jar).")
        print("  Option 2 (Local build):")
        print("    1. Ensure Java 8 JDK (Temurin 8) is installed.")
        print(f"    2. cd \"{output_dir}\" and run `gradle build` (Gradle 7.6.4).")
        print("    3. Copy `build/libs/jerkyandbones-1.12.2-1.0.0.jar` into `.minecraft/mods/`.")
        return 0
    except OSError as exc:
        print(f"Filesystem error while generating project: {exc}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"Texture generation error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())