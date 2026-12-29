
import requests
import threading
import csv
import os
from datetime import datetime

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.graphics import Color, Line, Rectangle, Ellipse
from kivy.uix.widget import Widget
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.button import Button
from kivy.uix.scrollview import ScrollView


Window.clearcolor = (0.035, 0.05, 0.07, 1)


# =================================
# TEMPERATURE HISTORY GRAPH
# =================================

class HistoryGraph(Widget):

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.values = []
        self.bind(size=self.redraw, pos=self.redraw)

    def set_values(self, values):
        self.values = values[-20:]
        self.redraw()

    def redraw(self, *args):

        self.canvas.after.clear()

        x = self.x + dp(25)
        y = self.y + dp(20)
        w = self.width - dp(40)
        h = self.height - dp(40)

        if w <= 0 or h <= 0:
            return

        with self.canvas.after:

            Color(0.07, 0.10, 0.14, 1)
            Rectangle(pos=self.pos, size=self.size)

            Color(0.20, 0.28, 0.34, 1)

            for i in range(5):
                gy = y + h * i / 4
                Line(points=[x, gy, x + w, gy], width=1)

            if not self.values:
                return

            low = min(self.values) - 1
            high = max(self.values) + 1

            if high <= low:
                high = low + 2

            points = []

            for i, value in enumerate(self.values):

                px = x + (
                    w * i / max(len(self.values) - 1, 1)
                )

                py = y + (
                    (value - low) / (high - low) * h
                )

                points.extend([px, py])

            Color(0.25, 0.85, 0.70, 1)

            if len(self.values) > 1:
                Line(points=points, width=2.5)

            for i in range(0, len(points), 2):
                Ellipse(
                    pos=(
                        points[i] - dp(3),
                        points[i + 1] - dp(3)
                    ),
                    size=(dp(6), dp(6))
                )


# =================================
# MAIN APPLICATION
# =================================

class WetBulbApp(App):

    def build(self):

        self.title = "WetBulb"

        self.loading = False

        self.history_file = os.path.join(
            self.user_data_dir,
            "wetbulb_history.csv"
        )

        self.root_layout = BoxLayout(
            orientation="vertical",
            padding=dp(20),
            spacing=dp(12),
            size_hint_y=None
        )

        self.root_layout.bind(
            minimum_height=self.root_layout.setter("height")
        )

        scroll = ScrollView()
        scroll.add_widget(self.root_layout)

        # APP TITLE

        self.add_label(
            "WETBULB",
            30,
            (1, 1, 1, 1)
        )

        self.location = self.add_label(
            "Detecting location...",
            14
        )

        # MAIN READING

        self.wetbulb = self.add_label(
            "--°C",
            55,
            (0.3, 0.85, 0.7, 1)
        )

        self.add_label(
            "WET-BULB TEMPERATURE",
            12
        )

        self.temperature = self.add_label(
            "Air temperature: --°C",
            18
        )

        self.humidity = self.add_label(
            "Humidity: --%",
            18
        )

        # RISK INFORMATION

        self.risk = self.add_label(
            "Waiting for weather data...",
            15
        )

        self.risk_info = self.add_label(
            "Wet-bulb temperature combines "
            "air temperature and humidity. "
            "It is not a complete measure "
            "of personal heat safety.",
            13
        )

        self.risk_info.height = dp(110)

        self.last_updated = self.add_label(
            "Last updated: --",
            12
        )

        # REFRESH BUTTON

        self.refresh_button = Button(
            text="REFRESH WEATHER",
            size_hint_y=None,
            height=dp(55),
            background_normal="",
            background_color=(0.15, 0.65, 0.55, 1),
            color=(1, 1, 1, 1)
        )

        self.refresh_button.bind(
            on_release=self.refresh_weather
        )

        self.root_layout.add_widget(
            self.refresh_button
        )

        # HISTORY GRAPH

        self.add_label(
            "TEMPERATURE HISTORY",
            21
        )

        self.graph = HistoryGraph(
            size_hint_y=None,
            height=dp(190)
        )

        self.root_layout.add_widget(
            self.graph
        )

        self.history = self.add_label(
            "No readings yet.",
            14
        )

        self.history.height = dp(150)

        self.add_label(
            "Weather data powered by Open-Meteo",
            11
        )

        # LOAD OLD HISTORY

        self.load_history()

        # INITIAL WEATHER UPDATE

        Clock.schedule_once(
            self.refresh_weather, 1
        )

        # AUTO REFRESH EVERY 15 MINUTES

        Clock.schedule_interval(
            self.refresh_weather, 900
        )

        return scroll

    # =================================
    # LABEL CREATOR
    # =================================

    def add_label(
        self,
        text,
        size=16,
        color=(0.8, 0.85, 0.9, 1)
    ):

        label = Label(
            text=text,
            font_size=dp(size),
            color=color,
            size_hint_y=None,
            height=dp(55),
            halign="center",
            valign="middle"
        )

        label.bind(
            size=lambda obj, value:
            setattr(obj, "text_size", value)
        )

        self.root_layout.add_widget(label)

        return label

    # =================================
    # LOAD SAVED HISTORY
    # =================================

    def load_history(self):

        try:

            if not os.path.exists(self.history_file):
                return

            with open(
                self.history_file,
                "r",
                newline=""
            ) as file:

                rows = list(csv.DictReader(file))

            recent = rows[-20:]

            values = [
                float(row["Wet Bulb"])
                for row in recent
            ]

            self.graph.set_values(values)

            self.history.text = "\n".join(
                f'{row["Time"]} | {row["Wet Bulb"]}°C'
                for row in recent[-5:][::-1]
            )

        except Exception as error:
            self.history.text = (
                "History error: " + str(error)
            )

    # =================================
    # REFRESH WEATHER
    # =================================

    def refresh_weather(self, *args):

        if self.loading:
            return

        self.loading = True

        self.refresh_button.text = "LOADING..."
        self.refresh_button.disabled = True

        threading.Thread(
            target=self.fetch_weather,
            daemon=True
        ).start()

    # =================================
    # FETCH LIVE WEATHER
    # =================================

    def fetch_weather(self):

        try:

            # DETECT LOCATION

            loc_response = requests.get(
                "https://ipwho.is/",
                timeout=15
            )

            loc_response.raise_for_status()

            loc = loc_response.json()

            if not loc.get("success"):
                raise Exception("Location detection failed")

            city = loc["city"]
            region = loc["region"]

            lat = loc["latitude"]
            lon = loc["longitude"]

            # GET WEATHER

            response = requests.get(
                "https://api.open-meteo.com/v1/forecast",
                params={
                    "latitude": lat,
                    "longitude": lon,
                    "current": (
                        "temperature_2m,"
                        "relative_humidity_2m,"
                        "wet_bulb_temperature_2m"
                    ),
                    "timezone": "auto"
                },
                timeout=20
            )

            response.raise_for_status()

            weather = response.json()["current"]

            temp = weather["temperature_2m"]
            humidity = weather["relative_humidity_2m"]
            wb = weather["wet_bulb_temperature_2m"]

            if temp is None or humidity is None or wb is None:
                raise Exception("Weather data unavailable")

            timestamp = datetime.now().strftime(
                "%d-%m-%Y %H:%M"
            )

            # SAVE READING

            new_file = not os.path.exists(
                self.history_file
            )

            with open(
                self.history_file,
                "a",
                newline=""
            ) as file:

                writer = csv.writer(file)

                if new_file:

                    writer.writerow([
                        "Time",
                        "Temperature",
                        "Humidity",
                        "Wet Bulb"
                    ])

                writer.writerow([
                    timestamp,
                    temp,
                    humidity,
                    wb
                ])

            # READ HISTORY

            with open(
                self.history_file,
                "r",
                newline=""
            ) as file:

                rows = list(csv.DictReader(file))

            recent = rows[-20:]

            values = [
                float(row["Wet Bulb"])
                for row in recent
            ]

            history_text = "\n".join(
                f'{row["Time"]} | {row["Wet Bulb"]}°C'
                for row in recent[-5:][::-1]
            )

            Clock.schedule_once(
                lambda dt: self.update_screen(
                    city,
                    region,
                    temp,
                    humidity,
                    wb,
                    history_text,
                    values
                )
            )

        except Exception as error:

            message = str(error)

            Clock.schedule_once(
                lambda dt, msg=message:
                self.show_error(msg)
            )

    # =================================
    # UPDATE DASHBOARD
    # =================================

    def update_screen(
        self,
        city,
        region,
        temp,
        humidity,
        wb,
        history_text,
        values
    ):

        self.location.text = f"{city}, {region}"

        self.wetbulb.text = f"{wb}°C"

        self.temperature.text = (
            f"Air temperature: {temp}°C"
        )

        self.humidity.text = (
            f"Humidity: {humidity}%"
        )

        # EDUCATIONAL INDICATORS

        if wb < 24:

            message = (
                "Lower wet-bulb reading. "
                "Continue monitoring conditions."
            )

        elif wb < 26:

            message = (
                "Elevated heat-stress potential. "
                "Take care in hot conditions."
            )

        else:

            message = (
                "High heat-stress potential. "
                "Seek cooler conditions and "
                "follow local safety guidance."
            )

        self.risk.text = message

        self.risk_info.text = (
            "Wet-bulb temperature alone cannot "
            "determine personal safety. Sunlight, "
            "wind, activity and clothing also "
            "affect heat stress."
        )

        self.last_updated.text = (
            "Last updated: "
            + datetime.now().strftime("%H:%M:%S")
        )

        # UPDATE GRAPH

        self.graph.set_values(values)

        # UPDATE HISTORY

        self.history.text = history_text

        # ENABLE BUTTON

        self.loading = False

        self.refresh_button.text = "REFRESH WEATHER"
        self.refresh_button.disabled = False

    # =================================
    # ERROR HANDLING
    # =================================

    def show_error(self, error):

        self.loading = False

        self.location.text = "Weather unavailable"

        self.risk.text = str(error)

        self.refresh_button.text = "TRY AGAIN"
        self.refresh_button.disabled = False


# =================================
# START APPLICATION
# =================================

if __name__ == "__main__":
    WetBulbApp().run()
    
