"""Appearance of the host-side GTK windows."""
import json

THEMES={"system":"System","light":"Light","dark":"Dark"}
ACCENTS={"system":("System",None), "blue":("Ocean blue","#275eac"),
         "teal":("Forest teal","#206657"), "violet":("Muted violet","#654896")}
DEFAULT=("system","system")


def valid(theme,accent):
    return isinstance(theme,str) and isinstance(accent,str) and theme in THEMES and accent in ACCENTS


def load(state):
    try:
        with (state/"appearance.json").open("rb") as source:
            settings=json.loads(source.read(1024))
        theme,accent=settings["theme"],settings["accent"]
        if valid(theme,accent):return theme,accent
    except (OSError,ValueError,TypeError,KeyError):
        pass
    return DEFAULT


def save(state,theme,accent,atomic):
    if not valid(theme,accent):raise ValueError("Choose a supported appearance and accent.")
    atomic(state/"appearance.json",json.dumps({"theme":theme,"accent":accent}))


class Appearance:
    def __init__(self,window,state):
        from gi.repository import Gtk
        self.settings=window.get_settings()
        self.system_theme=self.settings.get_property("gtk-theme-name")
        self.system_dark=self.settings.get_property("gtk-application-prefer-dark-theme")
        self.provider=Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(window.get_screen(),self.provider,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        window.get_style_context().add_class("prism-chrome")
        self.state=state
        self.current=None
        self.reload()
        self.settings.connect("notify::gtk-enable-animations",self.animation_changed)

    def reload(self):
        chosen=load(self.state)
        if chosen!=self.current:self.apply(*chosen)

    def animation_changed(self,*_):
        self.apply(*self.current)

    def apply(self,theme,accent):
        if not valid(theme,accent):return
        self.current=(theme,accent)
        # Explicit variants use Adwaita so Light also works on dark-only host themes.
        self.settings.set_property("gtk-theme-name",self.system_theme if theme=="system" else "Adwaita")
        self.settings.set_property("gtk-application-prefer-dark-theme",
                                   self.system_dark if theme=="system" else theme=="dark")
        colour=ACCENTS[accent][1]
        css="""
        .prism-chrome .session-card, .prism-chrome .settings-group {
            border: 1px solid alpha(@theme_fg_color, 0.17);
            border-radius: 10px;
            background-color: mix(@theme_bg_color, @theme_fg_color, 0.035);
        }
        .prism-chrome .session-card { padding: 12px; }
        .prism-chrome .settings-group { padding: 14px; }
        .prism-chrome .status-badge {
            padding: 3px 8px;
            border-radius: 6px;
            background-color: alpha(@theme_fg_color, 0.10);
            font-weight: bold;
        }
        .prism-chrome .status-badge.running { color: white; background-color: #28624c; }
        .prism-chrome .status-badge.pending { color: white; background-color: #805514; }
        .prism-chrome .status-badge.failed { color: white; background-color: #a33d43; }
        .prism-chrome notebook > header > tabs > tab { padding: 8px 13px; }
        """
        if colour:
            css+=f"""
            .prism-chrome notebook > header > tabs > tab:checked {{
                box-shadow: inset 0 -3px {colour};
            }}
            .prism-chrome button.suggested-action:not(:disabled) {{
                background-color: {colour}; background-image: none; color: white;
                border-color: alpha(black, 0.28);
            }}
            .prism-chrome button.suggested-action:hover:not(:disabled) {{
                background-color: shade({colour},0.90);
            }}
            """
            if self.settings.get_property("gtk-enable-animations"):
                css+=".prism-chrome button.suggested-action { transition: background-color 120ms ease-out; }"
        self.provider.load_from_data(css.encode())
