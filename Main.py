import sys
import json
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QPushButton,
    QLabel,
    QSlider,
    QFileDialog,
    QScrollArea,
    QFrame, QSizePolicy, QGridLayout,
)
from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput


class FileTile(QFrame):
    def __init__(self, file_path, parent=None):
        super().__init__(parent)

        self.setSizePolicy(
            QSizePolicy.Policy.Fixed,
            QSizePolicy.Policy.Fixed
        )

        self.setFixedHeight(120)

        self.file_path = Path(file_path)

        self.player = QMediaPlayer(self)
        self.audio_output = QAudioOutput(self)

        self.player.setAudioOutput(self.audio_output)
        self.audio_output.setVolume(1)

        self.setup_ui()

        self.player.setSource(
            QUrl.fromLocalFile(str(self.file_path.resolve()))
        )

        self.player.positionChanged.connect(self.update_position)
        self.player.durationChanged.connect(self.update_duration)
        self.player.playbackStateChanged.connect(self.update_play_button)
        self.player.errorOccurred.connect(self.handle_error)

        if not self.file_path.exists():
            self.top_label.setText("File not found")

    def setup_ui(self):
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setMinimumWidth(280)

        layout = QVBoxLayout(self)

        # Filename
        self.top_label = QLabel(f'{self.file_path.name} - Ready')
        self.top_label.setWordWrap(True)
        self.top_label.setStyleSheet("font-weight: bold;")

        # Seek bar
        self.position_slider = QSlider(Qt.Orientation.Horizontal)
        self.position_slider.setRange(0, 0)
        self.position_slider.sliderMoved.connect(
            self.player.setPosition
        )

        self.time_label = QLabel("00:00 / 00:00")
        self.time_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Playback controls
        controls = QHBoxLayout()

        self.play_button = QPushButton("Play")
        self.play_button.clicked.connect(self.toggle_playback)

        self.stop_button = QPushButton("Stop")
        self.stop_button.clicked.connect(self.player.stop)

        self.remove_button = QPushButton("Remove")
        self.remove_button.clicked.connect(self.remove_tile)

        controls.addWidget(self.play_button)
        controls.addWidget(self.stop_button)
        controls.addWidget(self.remove_button)

        # Assemble
        layout.addWidget(self.top_label)
        layout.addWidget(self.position_slider)
        layout.addWidget(self.time_label)
        layout.addLayout(controls)

    def toggle_playback(self):
        if not self.file_path.exists():
            self.top_label.setText("File not found")
            return

        if self.player.playbackState() == (
            QMediaPlayer.PlaybackState.PlayingState
        ):
            self.player.pause()
        else:
            self.player.play()

    def update_play_button(self, state):
        if state == QMediaPlayer.PlaybackState.PlayingState:
            self.play_button.setText("Pause")
            self.top_label.setText(f'{self.file_path.name} - Playing')
        elif state == QMediaPlayer.PlaybackState.PausedState:
            self.play_button.setText("Play")
            self.top_label.setText(f'{self.file_path.name} - Paused')
        else:
            self.play_button.setText("Play")
            self.top_label.setText(f'{self.file_path.name} - Stopped')

    def update_position(self, position):
        if not self.position_slider.isSliderDown():
            self.position_slider.setValue(position)

        self.update_time_label()

    def update_duration(self, duration):
        self.position_slider.setRange(0, duration)
        self.update_time_label()

    def update_time_label(self):
        position = self.player.position()
        duration = self.player.duration()

        self.time_label.setText(
            f"{self.format_time(position)} / "
            f"{self.format_time(duration)}"
        )

    def handle_error(self, error, message):
        if error != QMediaPlayer.Error.NoError:
            self.top_label.setText(f"{self.file_path.name} - Error: {message}")

    def remove_tile(self):
        self.player.stop()
        self.player.setSource(QUrl())
        self.deleteLater()

    def get_config(self):
        return {
            "path": str(self.file_path.resolve())
        }

    @staticmethod
    def format_time(milliseconds):
        seconds = milliseconds // 1000
        minutes, seconds = divmod(seconds, 60)
        hours, minutes = divmod(minutes, 60)

        if hours:
            return f"{hours:02}:{minutes:02}:{seconds:02}"

        return f"{minutes:02}:{seconds:02}"


class PlayerUI(QWidget):
    def __init__(self):
        super().__init__()

        self.setWindowTitle("Multi-Track Player")
        self.resize(900, 650)

        self.tiles = []
        self._closing = False

        self.setup_ui()

    def setup_ui(self):
        main_layout = QVBoxLayout(self)

        # Top controls
        toolbar = QHBoxLayout()

        self.add_button = QPushButton("Open File")
        self.add_button.clicked.connect(self.add_files)

        self.save_button = QPushButton("Save Config")
        self.save_button.clicked.connect(self.save_config)

        self.load_button = QPushButton("Load Config")
        self.load_button.clicked.connect(self.load_config)

        toolbar.addWidget(self.add_button)
        toolbar.addWidget(self.save_button)
        toolbar.addWidget(self.load_button)
        toolbar.addStretch()

        main_layout.addLayout(toolbar)

        # Scrollable tile area
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)

        self.tile_container = QWidget()
        self.grid = QGridLayout(self.tile_container)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop)
        self.grid.setSpacing(10)

        self.scroll_area.setWidget(self.tile_container)

        main_layout.addWidget(self.scroll_area)

    def add_files(self):
        files, _ = QFileDialog.getOpenFileNames(
            self,
            "Select Audio File",
            "",
            "Audio Files (*.mp3 *.wav *.flac *.ogg *.opus *.aac *.m4a *.wma *.aiff *.ape);;All Files (*)"
        )

        for file_path in files:
            self.add_tile(file_path)

    def add_tile(self, file_path):
        tile = FileTile(file_path, self.tile_container)

        self.tiles.append(tile)

        tile.destroyed.connect(
            lambda obj=None, t=tile: self.remove_from_list(t)
        )

        self.rearrange_tiles()

    def remove_from_list(self, tile):
        if self._closing:
            return

        if tile not in self.tiles:
            return

        self.tiles.remove(tile)
        tile.deleteLater()

        self.rearrange_tiles()

    def rearrange_tiles(self):
        if self._closing:
            return

        # Remove existing grid placements
        while self.grid.count():
            self.grid.takeAt(0)

        # Two-column layout
        for index, tile in enumerate(self.tiles):
            row = index // 3
            column = index % 3

            self.grid.addWidget(tile, row, column)

    def save_config(self):
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Save Configuration",
            "",
            "JSON Files (*.json)"
        )

        if not file_path:
            return

        config = {
            "version": 1,
            "tracks": [
                tile.get_config() for tile in self.tiles
            ]
        }

        try:
            with open(file_path, "w", encoding="utf-8") as file:
                json.dump(config, file, indent=4)

        except OSError as error:
            self.setWindowTitle(f"Save failed: {error}")
            return


    def load_config(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Load Configuration",
            "",
            "JSON Files (*.json)"
        )

        if not file_path:
            return

        try:
            with open(file_path, "r", encoding="utf-8") as file:
                config = json.load(file)

            if config.get("version") != 1:
                raise ValueError("Unsupported configuration version")

            tracks = config.get("tracks")

            if not isinstance(tracks, list):
                raise ValueError("Invalid track list")

            if not all(
                isinstance(track, dict)
                and isinstance(track.get("path"), str)
                for track in tracks
            ):
                raise ValueError("Invalid track configuration")

        except (OSError, json.JSONDecodeError, ValueError) as error:
            self.setWindowTitle(f"Load failed: {error}")
            return

        # Clear existing players
        for tile in self.tiles[:]:
            tile.remove_tile()

        # Restore tracks
        for track in tracks:
            self.add_tile(track["path"])

    def closeEvent(self, event):
        self._closing = True
        event.accept()


if __name__ == "__main__":
    app = QApplication(sys.argv)

    window = PlayerUI()
    window.show()

    sys.exit(app.exec())
