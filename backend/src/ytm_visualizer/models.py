"""Core Pydantic data models shared across backend, emulator API, and device payload."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class RGBColor(BaseModel):
    """8-bit RGB color triplet."""

    r: int = Field(ge=0, le=255)
    g: int = Field(ge=0, le=255)
    b: int = Field(ge=0, le=255)

    def as_tuple(self) -> tuple[int, int, int]:
        return (self.r, self.g, self.b)

    def to_hex(self) -> str:
        return f"#{self.r:02x}{self.g:02x}{self.b:02x}"


class ColorPalette(BaseModel):
    """Three-color accent palette derived from album art or defaults."""

    primary: RGBColor = Field(default_factory=lambda: RGBColor(r=255, g=48, b=79))
    secondary: RGBColor = Field(default_factory=lambda: RGBColor(r=255, g=138, b=61))
    accent: RGBColor = Field(default_factory=lambda: RGBColor(r=240, g=244, b=255))

    def as_lists(self) -> list[list[int]]:
        return [
            [self.primary.r, self.primary.g, self.primary.b],
            [self.secondary.r, self.secondary.g, self.secondary.b],
            [self.accent.r, self.accent.g, self.accent.b],
        ]


class PlayerState(str, Enum):
    PLAYING = "PLAYING"
    PAUSED = "PAUSED"
    BUFFERING = "BUFFERING"
    IDLE = "IDLE"
    UNKNOWN = "UNKNOWN"


class DisplayMode(str, Enum):
    VISUALIZER = "VISUALIZER"
    VISUALIZER_ONLY = "VISUALIZER_ONLY"
    PIXEL_ART = "PIXEL_ART"


class ColorTheme(str, Enum):
    RAINBOW = "RAINBOW"
    NEON = "NEON"
    CYBERPUNK = "CYBERPUNK"
    FIRE = "FIRE"
    OCEAN = "OCEAN"
    YTM_RED = "YTM_RED"


class ArtPack(str, Enum):
    ALL = "ALL"
    CLASSIC = "CLASSIC"
    BROFORCE = "BROFORCE"
    SCIFI = "SCIFI"
    SYNTHWAVE = "SYNTHWAVE"
    CHRISTMAS = "CHRISTMAS"


class PixelArtScene(str, Enum):
    AUTO = "AUTO"
    # Classic Arcade
    MARIO = "MARIO"
    ZELDA_CAVE = "ZELDA_CAVE"
    DONKEY_KONG = "DONKEY_KONG"
    GALAGA = "GALAGA"
    SPACE_INVADERS = "SPACE_INVADERS"
    TETRIS = "TETRIS"
    PACMAN = "PACMAN"
    DUCK_HUNT = "DUCK_HUNT"
    BREAKOUT = "BREAKOUT"
    # Broforce
    RAMBRO = "RAMBRO"
    CHOPPER = "CHOPPER"
    RED_BARREL = "RED_BARREL"
    FREEDOM_EAGLE = "FREEDOM_EAGLE"
    BROMINATOR = "BROMINATOR"
    BRODATOR = "BRODATOR"
    THE_BRODE = "THE_BRODE"
    CHECKPOINT = "CHECKPOINT"
    HELLFIRE = "HELLFIRE"
    # 8-Bit Sci-Fi & Movies
    LIGHTSABER = "LIGHTSABER"
    DELOREAN = "DELOREAN"
    GHOSTBUSTERS = "GHOSTBUSTERS"
    MATRIX_RAIN = "MATRIX_RAIN"
    TRON_CYCLES = "TRON_CYCLES"
    ET_MOON = "ET_MOON"
    TREX_STORM = "TREX_STORM"
    TARDIS = "TARDIS"
    HAL_9000 = "HAL_9000"
    # 80s Neon / Synthwave
    OUTRUN_SUN = "OUTRUN_SUN"
    CASSETTE = "CASSETTE"
    BOOMBOX = "BOOMBOX"
    NEON_PALMS = "NEON_PALMS"
    VINYL_SPIN = "VINYL_SPIN"
    ARCADE_CAB = "ARCADE_CAB"
    NEON_FLAMINGO = "NEON_FLAMINGO"
    RETRO_TV = "RETRO_TV"
    KITT_SCANNER = "KITT_SCANNER"
    # Christmas
    STRING_LIGHTS = "STRING_LIGHTS"
    COZY_HEARTH = "COZY_HEARTH"
    SNOW_GLOBE = "SNOW_GLOBE"
    PIXEL_WREATH = "PIXEL_WREATH"
    REINDEER_SLEIGH = "REINDEER_SLEIGH"
    CANDY_CANE = "CANDY_CANE"
    PINE_TREE = "PINE_TREE"
    WINDOW_CANDLE = "WINDOW_CANDLE"
    PRESENT_TRAIN = "PRESENT_TRAIN"


class TextStyle(str, Enum):
    STATIC = "STATIC"
    SCROLL = "SCROLL"


class SourceMode(str, Enum):
    CAST = "CAST"
    MOCK = "MOCK"


class AudioMode(str, Enum):
    SIMULATED = "SIMULATED"
    MIC = "MIC"
    OFF = "OFF"


class VisualizerStyle(str, Enum):
    BARS = "BARS"
    MIRROR = "MIRROR"
    DOTS = "DOTS"
    WAVE = "WAVE"


class SpeakerOverlay(BaseModel):
    """Temporary full-screen speaker, theme, or mode OSD triggered by buttons or web UI."""

    active: bool = True
    overlay_type: str = "speaker"
    speaker_name: str = ""
    theme: str | None = None
    mode: str | None = None
    is_group: bool = False
    index: int = 0
    total: int = 0
    remaining_sec: float = 0.0
    duration_sec: float = 3.0
    message: str | None = None


class SpeakerInfo(BaseModel):
    """Discovered Google Cast / Nest speaker or speaker group."""

    id: str
    name: str
    model: str = "Google Cast"
    cast_type: str = "audio"
    is_group: bool = False
    app_id: str | None = None
    app_name: str | None = None
    is_youtube_music: bool = False
    player_state: PlayerState = PlayerState.IDLE
    volume_level: float = Field(default=0.5, ge=0.0, le=1.0)
    volume_muted: bool = False
    title: str | None = None
    artist: str | None = None
    album: str | None = None
    artwork_url: str | None = None
    content_id: str | None = None
    duration_sec: float | None = None
    position_sec: float | None = None
    position_updated_at: float | None = None
    content_id: str | None = None
    connected: bool = False


class NowPlaying(BaseModel):
    """Unified active track + speaker state rendered by the LED matrix and sent to UI."""

    active: bool = False
    speaker_id: str | None = None
    speaker_name: str | None = None
    speaker_model: str | None = None
    is_group: bool = False
    active_speakers: list[str] = Field(default_factory=list)
    app_name: str | None = None
    is_youtube_music: bool = False
    player_state: PlayerState = PlayerState.IDLE
    title: str = ""
    artist: str = ""
    album: str = ""
    artwork_url: str | None = None
    content_id: str | None = None
    duration_sec: float | None = None
    position_sec: float | None = None
    palette: ColorPalette = Field(default_factory=ColorPalette)
    source: SourceMode = SourceMode.CAST
    updated_at: float = 0.0


class DeviceNowPlayingPayload(BaseModel):
    """Compact payload streamed/polled by the Interstate 75 W (RP2350) firmware."""

    active: bool
    state: PlayerState
    title: str
    artist: str
    album: str
    speaker: str
    is_group: bool
    position_sec: float | None = None
    duration_sec: float | None = None
    display_mode: DisplayMode = DisplayMode.VISUALIZER
    color_theme: ColorTheme = ColorTheme.RAINBOW
    art_pack: ArtPack = ArtPack.CLASSIC
    pixel_art_scene: PixelArtScene = PixelArtScene.AUTO
    text_style: TextStyle = TextStyle.STATIC
    visualizer_style: VisualizerStyle = VisualizerStyle.BARS
    brightness: float = Field(default=0.95, ge=0.1, le=1.0)
    mic_sensitivity: float = Field(default=1.0, ge=0.2, le=3.0)
    active_speaker_count: int = 0
    palette: list[list[int]]
    artwork_rgb888_b64: str | None = None
    remote_bands: list[float] | None = None
    remote_bands_seq_b64: str | None = None
    remote_bands_fps: int | None = None
    remote_audio_source: str | None = None
    overlay: SpeakerOverlay | None = None
    ota_job_id: str | None = None
    needs_registration: bool = False


class MatrixDimensions(BaseModel):
    """LED matrix pixel dimensions reported by firmware."""

    width: int = Field(default=32, ge=1)
    height: int = Field(default=32, ge=1)


class OtaFileEntry(BaseModel):
    """Single firmware file entry in the OTA manifest."""

    name: str
    sha256: str
    size: int


class OtaManifest(BaseModel):
    """Bundled firmware manifest served to devices and the web UI."""

    available: bool = False
    version: str = ""
    build_id: str = ""
    job_id: str = ""
    files: list[OtaFileEntry] = Field(default_factory=list)


class OtaStatusReport(BaseModel):
    """OTA progress/result reported by an Interstate 75 W unit."""

    device_id: str = Field(min_length=1)
    job_id: str = ""
    status: str = Field(min_length=1)
    detail: str = ""
    version: str = ""
    progress: float | None = None


class OtaPushRequest(BaseModel):
    """Manual OTA push trigger from the web UI."""

    device_id: str | None = None


class DeviceRegistrationRequest(BaseModel):
    """Registration payload sent by an Interstate 75 W unit on boot/Wi-Fi join."""

    device_id: str = Field(min_length=1)
    name: str = "Interstate 75 W"
    ip: str = ""
    firmware_version: str = "0.1.0"
    firmware_build: str | None = None
    matrix: MatrixDimensions = Field(default_factory=MatrixDimensions)
    capabilities: list[str] = Field(default_factory=list)


class RegisteredDevice(BaseModel):
    """Stored metadata for a registered Interstate 75 W matrix controller."""

    device_id: str
    name: str
    ip: str
    firmware_version: str
    firmware_build: str | None = None
    matrix: MatrixDimensions
    capabilities: list[str]
    last_seen: float
    ota_status: str = "idle"
    ota_detail: str = ""
    ota_job_id: str | None = None
    ota_updated_at: float | None = None
    update_available: bool = False
    online: bool = True


class DeviceRegistrationResponse(BaseModel):
    """Backend settings & polling instructions returned after device registration."""

    device_id: str
    display_mode: DisplayMode
    color_theme: ColorTheme
    art_pack: ArtPack = ArtPack.CLASSIC
    pixel_art_scene: PixelArtScene
    text_style: TextStyle
    visualizer_style: VisualizerStyle = VisualizerStyle.BARS
    selected_speaker_id: str | None = None
    brightness: float
    mic_sensitivity: float = 1.0
    poll_url: str = "/api/device/now-playing"
    poll_interval_ms: int = 500


class AppSettings(BaseModel):
    """Runtime visualizer & source settings."""

    source: SourceMode = SourceMode.CAST
    display_mode: DisplayMode = DisplayMode.VISUALIZER
    color_theme: ColorTheme = ColorTheme.RAINBOW
    art_pack: ArtPack = ArtPack.CLASSIC
    pixel_art_scene: PixelArtScene = PixelArtScene.AUTO
    text_style: TextStyle = TextStyle.STATIC
    visualizer_style: VisualizerStyle = VisualizerStyle.BARS
    selected_speaker_id: str | None = None
    youtube_music_only: bool = True
    audio_mode: AudioMode = AudioMode.SIMULATED
    brightness: float = Field(default=0.95, ge=0.1, le=1.0)
    mic_sensitivity: float = Field(default=1.0, ge=0.2, le=3.0)


class SettingsUpdate(BaseModel):
    """Partial update payload for POST /api/settings."""

    source: SourceMode | None = None
    display_mode: DisplayMode | None = None
    color_theme: ColorTheme | None = None
    art_pack: ArtPack | None = None
    pixel_art_scene: PixelArtScene | None = None
    text_style: TextStyle | None = None
    visualizer_style: VisualizerStyle | None = None
    selected_speaker_id: str | None = None
    youtube_music_only: bool | None = None
    audio_mode: AudioMode | None = None
    brightness: float | None = Field(default=None, ge=0.1, le=1.0)
    mic_sensitivity: float | None = Field(default=None, ge=0.2, le=3.0)


class StateSnapshot(BaseModel):
    """Full state snapshot delivered to the emulator UI."""

    now_playing: NowPlaying
    speakers: list[SpeakerInfo] = Field(default_factory=list)
    active_speaker_count: int = 0
    settings: AppSettings = Field(default_factory=AppSettings)
    overlay: SpeakerOverlay | None = None
    current_pixel_art: str = "mario"
    cast_status: str = "idle"
    cast_error: str | None = None
    devices: list[RegisteredDevice] = Field(default_factory=list)
    firmware_available: OtaManifest | None = None
