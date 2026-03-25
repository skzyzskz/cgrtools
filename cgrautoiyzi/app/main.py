"""CGR Tools — Desktop GUI entry point."""
import sys, os

_BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _BASE not in sys.path:
    sys.path.insert(0, _BASE)

import customtkinter as ctk
import urllib3
urllib3.disable_warnings()

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")

from app.login import LoginScreen
from app.dashboard import Dashboard
from app.tools.dorker_tool import DorkerTool
from app.tools.checker_tool import CheckerTool
from app.tools.card_tool import CardTool
from app.tools.moneris_dorker_tool import MonerisDorkerTool
from app.tools.moneris_card_tool import MonerisCardTool
from app.tools.generator_tool import GeneratorTool
from app.tools.settings_tool import SettingsTool


class CGRToolsApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("CGR Tools v1.0")
        self.geometry("1140x740")
        self.minsize(960, 640)
        self.configure(fg_color='#0a0a0a')

        # skip login, go straight to dashboard
        self._show_dashboard()

    def _show_dashboard(self):
        dash = Dashboard(self)
        dash.register_tool("Dorker", DorkerTool)
        dash.register_tool("Auto-Iyzi", CheckerTool)
        dash.register_tool("Card Checker", CardTool)
        dash.register_tool("Moneris Dorker", MonerisDorkerTool)
        dash.register_tool("Moneris Card", MonerisCardTool)
        dash.register_tool("Generator", GeneratorTool)
        dash.register_tool("Settings", SettingsTool)
        dash.switch_tool("Dorker")


if __name__ == '__main__':
    app = CGRToolsApp()
    app.mainloop()
