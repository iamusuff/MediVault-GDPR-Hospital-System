"""
ui.py - MediVault design system.

The look follows Apple's system design language (adapted from the author's
Astera Studio project):

  * Tokens   Apple system palette. Light: grouped-grey paper, white surfaces,
             near-black ink, #0071e3 tint. Dark: true black paper, #1C1C1E cards.
  * Colour means something: blue = "you can click this"; green/indigo/red/orange
             = status only, always shown as icon + word (never colour alone).
  * Glass    only on chrome and cards (frosted, with a light-catching rim), lit
             by a slowly drifting ambient glow; solid under "reduce transparency".
  * Motion   short ease-out entrances and press feedback; off under "reduce motion".

Everything user-supplied is HTML-escaped before it is placed in markup.
"""

from html import escape

import streamlit as st

import config
import icons

# ---------------------------------------------------------------------------
# Tokens (mirror .streamlit/config.toml)
# ---------------------------------------------------------------------------
TOKENS = {
    "light": {
        "paper": "#f2f2f7", "surface": "#ffffff", "raised": "#ffffff", "sunken": "#e9e9ee",
        "ink": "#1d1d1f", "muted": "#636366", "faint": "#aeaeb2", "line": "#e2e2e7", "line_strong": "#c7c7cc",
        "tint": "#0071e3", "tint_hover": "#0077ed", "tint_text": "#005bbf", "tint_soft": "rgb(0 113 227 / 0.10)",
        "ok": "#1e7f3b", "ok_dot": "#34c759", "ok_soft": "rgb(52 199 89 / 0.14)",
        "run": "#5856d6", "run_dot": "#5856d6", "run_soft": "rgb(88 86 214 / 0.12)",
        "fail": "#c00013", "fail_dot": "#ff3b30", "fail_soft": "rgb(255 59 48 / 0.11)",
        "warn": "#b25000", "warn_dot": "#ff9500", "warn_soft": "rgb(255 149 0 / 0.14)",
        "series": "#0071e3",
        "glow_a": "rgb(0 122 255 / 0.30)", "glow_b": "rgb(94 92 230 / 0.24)", "glow_c": "rgb(48 176 199 / 0.24)",
        "glass_bar": "rgb(249 249 251 / 0.72)",
        "card_bg": "linear-gradient(155deg, rgb(255 255 255 / 0.5), rgb(255 255 255 / 0.12) 45%, "
                   "rgb(255 255 255 / 0.22)), rgb(255 255 255 / 0.5)",
        "card_shadow": "0 1px 1px rgb(0 0 0 / 0.03), 0 16px 36px -16px rgb(40 70 160 / 0.28), "
                       "inset 0 1px 0 rgb(255 255 255 / 0.9), inset 0 -1px 0 rgb(255 255 255 / 0.35)",
        "card_rim": "linear-gradient(140deg, rgb(255 255 255 / 1), rgb(255 255 255 / 0.3) 35%, "
                    "rgb(255 255 255 / 0.12) 62%, rgb(255 255 255 / 0.85))",
        "inset_fill": "rgb(0 0 0 / 0.035)", "hover_fill": "rgb(0 0 0 / 0.035)", "select_fill": "rgb(0 0 0 / 0.06)",
        "thumb_shadow": "0 3px 8px rgb(0 0 0 / 0.12), 0 1px 1px rgb(0 0 0 / 0.04)",
    },
    "dark": {
        "paper": "#000000", "surface": "#1c1c1e", "raised": "#3a3a3c", "sunken": "#2c2c2e",
        "ink": "#f5f5f7", "muted": "#98989d", "faint": "#636366", "line": "#2c2c2e", "line_strong": "#48484a",
        "tint": "#0071e3", "tint_hover": "#0077ed", "tint_text": "#4da6ff", "tint_soft": "rgb(41 151 255 / 0.16)",
        "ok": "#30d158", "ok_dot": "#30d158", "ok_soft": "rgb(48 209 88 / 0.16)",
        "run": "#8e8cff", "run_dot": "#7d7aff", "run_soft": "rgb(125 122 255 / 0.18)",
        "fail": "#ff6961", "fail_dot": "#ff453a", "fail_soft": "rgb(255 69 58 / 0.16)",
        "warn": "#ffb340", "warn_dot": "#ff9f0a", "warn_soft": "rgb(255 159 10 / 0.16)",
        "series": "#0a84ff",
        "glow_a": "rgb(10 132 255 / 0.20)", "glow_b": "rgb(94 92 230 / 0.20)", "glow_c": "rgb(64 200 224 / 0.12)",
        "glass_bar": "rgb(22 22 24 / 0.72)",
        "card_bg": "rgb(36 36 40 / 0.55)",
        "card_shadow": "0 12px 32px -14px rgb(0 0 0 / 0.7), inset 0 1px 0 rgb(255 255 255 / 0.07)",
        "card_rim": "linear-gradient(140deg, rgb(255 255 255 / 0.22), rgb(255 255 255 / 0.04) 40%, "
                    "rgb(255 255 255 / 0.02) 62%, rgb(255 255 255 / 0.12))",
        "inset_fill": "rgb(255 255 255 / 0.05)", "hover_fill": "rgb(255 255 255 / 0.05)", "select_fill": "rgb(255 255 255 / 0.10)",
        "thumb_shadow": "0 3px 8px rgb(0 0 0 / 0.5)",
    },
}

FONT = ("-apple-system, BlinkMacSystemFont, 'SF Pro Text', 'Inter', 'Segoe UI Variable Text', "
        "'Segoe UI', system-ui, sans-serif")


def mode() -> str:
    """Current appearance, as reported by the browser (follows the theme menu / OS)."""
    try:
        return "dark" if st.context.theme.type == "dark" else "light"
    except Exception:
        return "light"


def tokens() -> dict:
    return TOKENS[mode()]


# ---------------------------------------------------------------------------
# Icons: Phosphor (same family and status mapping as Astera's StatusBadge):
#   ok = CheckCircle (fill), fail = WarningCircle (fill), warn = Warning,
#   run = CircleNotch (bold, spinning), neutral = CircleDashed (bold), clock = Clock
# ---------------------------------------------------------------------------
_ICON_MAP = {
    "ok": ("check-circle", "fill"), "fail": ("warning-circle", "fill"), "warn": ("warning", "regular"),
    "run": ("circle-notch", "bold"), "neutral": ("circle-dashed", "bold"), "clock": ("clock", "regular"),
    "lock": ("lock-simple", "regular"), "info": ("info", "regular"), "shield": ("shield-check", "regular"),
    "fingerprint": ("fingerprint", "regular"), "database": ("database", "regular"),
}
_ICONS = _ICON_MAP  # names usable with icon()


def icon(name: str, size: int = 16) -> str:
    glyph, weight = _ICON_MAP[name]
    return icons.svg(glyph, weight, size, "mv-spin" if name == "run" else "")

def logo_mark(size: int = 28) -> str:
    """App-icon squircle: a shield (protection) with a medical cross (care)."""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32" width="{size}" height="{size}" aria-hidden="true">'
        '<defs><linearGradient id="mvg" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="#3c9bff"/><stop offset="1" stop-color="#005fd6"/></linearGradient></defs>'
        '<rect width="32" height="32" rx="8" fill="url(#mvg)"/>'
        '<path d="M16 6.5l7.5 3v6c0 4.7-3.2 8.6-7.5 10-4.3-1.4-7.5-5.3-7.5-10v-6z" fill="none" '
        'stroke="#fff" stroke-width="2" stroke-linejoin="round"/>'
        '<path d="M16 12v7.5M12.25 15.75h7.5" stroke="#fff" stroke-width="2.4" stroke-linecap="round"/></svg>'
    )


# ---------------------------------------------------------------------------
# Global stylesheet
# ---------------------------------------------------------------------------
def inject_css() -> None:
    t = tokens()
    css = f"""
<style>
.stApp {{
  --mv-paper:{t['paper']}; --mv-surface:{t['surface']}; --mv-raised:{t['raised']}; --mv-sunken:{t['sunken']};
  --mv-ink:{t['ink']}; --mv-muted:{t['muted']}; --mv-faint:{t['faint']}; --mv-line:{t['line']}; --mv-line-strong:{t['line_strong']};
  --mv-tint:{t['tint']}; --mv-tint-hover:{t['tint_hover']}; --mv-tint-text:{t['tint_text']}; --mv-tint-soft:{t['tint_soft']};
  --mv-ok:{t['ok']}; --mv-ok-dot:{t['ok_dot']}; --mv-ok-soft:{t['ok_soft']};
  --mv-run:{t['run']}; --mv-run-dot:{t['run_dot']}; --mv-run-soft:{t['run_soft']};
  --mv-fail:{t['fail']}; --mv-fail-dot:{t['fail_dot']}; --mv-fail-soft:{t['fail_soft']};
  --mv-warn:{t['warn']}; --mv-warn-dot:{t['warn_dot']}; --mv-warn-soft:{t['warn_soft']};
  --mv-inset:{t['inset_fill']}; --mv-hover:{t['hover_fill']}; --mv-select:{t['select_fill']};
  --mv-ease: cubic-bezier(0.23, 1, 0.32, 1);
  font-family: {FONT};
  letter-spacing: -0.011em;
  -webkit-font-smoothing: antialiased;
  text-rendering: optimizeLegibility;
  background: var(--mv-paper);
}}
.stApp h1, .stApp h2, .stApp h3 {{ text-wrap: balance; letter-spacing: -0.02em; }}
.stApp p {{ text-wrap: pretty; }}

/* ---------- Ambient light behind the glass (three drifting colour fields) ---------- */
.stApp::before, .stApp::after {{
  content: ""; position: fixed; z-index: 0; pointer-events: none; border-radius: 50%;
  will-change: transform;
}}
.stApp::before {{
  top: -25vmax; left: -15vmax; width: 75vmax; height: 75vmax;
  background: radial-gradient(closest-side, {t['glow_a']}, transparent);
  animation: mv-drift-a 40s ease-in-out infinite;
}}
.stApp::after {{
  top: 15vh; right: -25vmax; width: 70vmax; height: 70vmax;
  background: radial-gradient(closest-side, {t['glow_b']}, transparent);
  animation: mv-drift-b 48s ease-in-out infinite;
}}
[data-testid="stAppViewContainer"] {{
  background: radial-gradient(80vmax 80vmax at 30% 120%, {t['glow_c']}, transparent 60%);
}}
[data-testid="stAppViewContainer"], [data-testid="stMain"], [data-testid="stHeader"] {{
  background-color: transparent !important; position: relative; z-index: 1;
}}
@keyframes mv-drift-a {{ 50% {{ transform: translate3d(8vw, 6vh, 0) scale(1.15); }} }}
@keyframes mv-drift-b {{ 50% {{ transform: translate3d(-10vw, -4vh, 0) scale(0.9); }} }}

/* ---------- Chrome ---------- */
[data-testid="stDecoration"] {{ display: none; }}
[data-testid="stHeader"] {{ height: 2.75rem; }}
[data-testid="stMainBlockContainer"] {{ padding: 1.6rem 2.5rem 2rem; max-width: 1240px; }}
[data-testid="stSidebar"] > div:first-child {{
  background: {t['glass_bar']}; backdrop-filter: saturate(180%) blur(20px);
}}
[data-testid="stSidebar"] {{ border-right: 1px solid var(--mv-line); }}
[data-testid="stSidebarUserContent"] {{ padding-top: 0; }}
[data-testid="stSidebarHeader"] {{ height: 3.25rem; padding-top: .55rem; padding-bottom: 0; }}

/* ---------- Glass cards: every keyed card_* container, forms ---------- */
.stApp [class*="st-key-card_"], .stApp [data-testid="stForm"] {{
  position: relative; isolation: isolate;
  background: {t['card_bg']};
  backdrop-filter: saturate(200%) blur(30px);
  box-shadow: {t['card_shadow']};
  border: none !important; border-radius: 20px !important;
  padding: 1.15rem 1.25rem 1.2rem !important;
  animation: mv-rise .5s var(--mv-ease) both;
}}
.stApp [class*="st-key-card_"]::before, .stApp [data-testid="stForm"]::before {{
  content: ""; position: absolute; inset: 0; z-index: -1; border-radius: inherit; padding: 1px;
  background: {t['card_rim']};
  -webkit-mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0);
  -webkit-mask-composite: xor; mask-composite: exclude; pointer-events: none;
}}
@keyframes mv-rise {{ from {{ opacity: 0; transform: translateY(8px); }} }}

/* ---------- Typography helpers ---------- */
.stApp .mv-title {{ font-size: 34px !important; line-height: 1.1 !important; font-weight: 700 !important; letter-spacing: -0.025em; margin: 0 !important; padding: 0 !important; color: var(--mv-ink); }}
.stApp .mv-header [data-testid="stHeaderActionElements"] {{ display: none; }}
.mv-desc {{ margin: .45rem 0 0; font-size: 15.5px; color: var(--mv-muted); max-width: 70ch; }}
.mv-header {{ padding-bottom: 1.4rem; display: flex; flex-wrap: wrap; align-items: flex-end; gap: .4rem 1rem; }}
.mv-header-row {{ display: flex; align-items: center; flex-wrap: wrap; gap: .5rem .75rem; }}
.stApp .mv-section {{ font-size: 17px; line-height: 1.3; font-weight: 600; letter-spacing: -0.02em; margin: 0; padding: 0; color: var(--mv-ink); }}
.mv-sub {{ font-size: 13.5px; color: var(--mv-muted); margin: .15rem 0 0; }}
.mv-label {{ font-size: 13px; font-weight: 600; color: var(--mv-ink); margin: 0 0 .5rem; }}
.mv-muted {{ color: var(--mv-muted); }}
.mv-mono {{ font-variant-numeric: tabular-nums; }}

/* ---------- KPI strip: one panel, hairline dividers ---------- */
.mv-kpis {{
  display: grid; grid-template-columns: repeat(var(--n), minmax(0, 1fr));
  border-radius: 20px; overflow: hidden; position: relative; isolation: isolate;
  background: {t['card_bg']}; backdrop-filter: saturate(200%) blur(30px); box-shadow: {t['card_shadow']};
  animation: mv-rise .5s var(--mv-ease) both; margin-bottom: .35rem;
}}
.mv-kpi {{ padding: 1rem 1.25rem 1.05rem; display: flex; flex-direction: column; gap: .2rem; min-width: 0; }}
.mv-kpi + .mv-kpi {{ border-left: 1px solid var(--mv-line); }}
.mv-kpi dt {{ font-size: 13px; color: var(--mv-muted); display: flex; align-items: center; gap: .35rem; }}
.mv-kpi dd {{ margin: 0; }}
.mv-kpi .v {{ font-size: 30px; font-weight: 600; letter-spacing: -0.025em; line-height: 1.15;
  font-variant-numeric: tabular-nums; color: var(--mv-ink); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.mv-kpi .n {{ font-size: 13px; color: var(--mv-muted); }}
.mv-kpi .n.fail {{ color: var(--mv-fail); }} .mv-kpi .n.warn {{ color: var(--mv-warn); }} .mv-kpi .n.ok {{ color: var(--mv-ok); }}
.mv-kpi dt .mv-ico-warn {{ color: var(--mv-warn-dot); display: inline-flex; }}

/* ---------- Status badges: icon + word; only "fail" is loud ---------- */
.mv-badge {{ display: inline-flex; align-items: center; gap: .35rem; height: 24px; padding: 0 .65rem 0 .5rem;
  border-radius: 999px; font-size: 13px; font-weight: 500; line-height: 1; white-space: nowrap;
  color: var(--mv-muted); background: var(--mv-inset); }}
.mv-badge svg {{ flex-shrink: 0; }}
.mv-badge.ok svg {{ color: var(--mv-ok-dot); }} .mv-badge.run svg {{ color: var(--mv-run-dot); }}
.mv-badge.warn svg {{ color: var(--mv-warn-dot); }} .mv-badge.neutral svg {{ color: var(--mv-faint); }}
.mv-badge.fail {{ color: var(--mv-fail); background: var(--mv-fail-soft); }} .mv-badge.fail svg {{ color: var(--mv-fail-dot); }}
.mv-badge.plain {{ background: transparent; padding: 0; height: auto; }}
.mv-spin {{ animation: mv-spin 1.1s linear infinite; }}
@keyframes mv-spin {{ to {{ transform: rotate(360deg); }} }}

/* ---------- Banners (said once, in plain words) ---------- */
.mv-banner {{ display: flex; gap: .65rem; align-items: flex-start; border-radius: 16px; padding: .85rem 1rem;
  font-size: 14px; color: var(--mv-ink); margin: 0 0 1rem; animation: mv-rise .45s var(--mv-ease) both; }}
.mv-banner .i {{ display: inline-flex; margin-top: 1px; }}
.mv-banner b {{ font-weight: 600; }}
.mv-banner.warn {{ background: var(--mv-warn-soft); }} .mv-banner.warn .i {{ color: var(--mv-warn-dot); }}
.mv-banner.fail {{ background: var(--mv-fail-soft); }} .mv-banner.fail .i {{ color: var(--mv-fail-dot); }}
.mv-banner.ok {{ background: var(--mv-ok-soft); }} .mv-banner.ok .i {{ color: var(--mv-ok-dot); }}
.mv-banner.info {{ background: var(--mv-tint-soft); }} .mv-banner.info .i {{ color: var(--mv-tint-text); }}

/* ---------- Status tiles (like "Data sources") ---------- */
.mv-tiles {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: .9rem; margin: .2rem 0 1.4rem; }}
.mv-tile {{ position: relative; isolation: isolate; border-radius: 16px; padding: .85rem 1rem .9rem;
  background: {t['card_bg']}; backdrop-filter: saturate(200%) blur(30px); box-shadow: {t['card_shadow']};
  display: flex; flex-direction: column; gap: .45rem; transition: transform .3s var(--mv-ease);
  animation: mv-rise .5s var(--mv-ease) both; }}
.mv-tile:hover {{ transform: translateY(-2px); }}
.mv-tile.fail {{ box-shadow: {t['card_shadow']}, 0 0 0 1px color-mix(in srgb, var(--mv-fail-dot) 45%, transparent); }}
.mv-tile .top {{ display: flex; align-items: center; justify-content: space-between; gap: .5rem; }}
.mv-tile .name {{ font-weight: 600; font-size: 15px; color: var(--mv-ink); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.mv-tile .sub {{ font-size: 13px; color: var(--mv-muted); }}
.mv-tile .sub.warn {{ color: var(--mv-warn); }} .mv-tile .sub.fail {{ color: var(--mv-fail); }}

/* ---------- Inset list (recent activity) ---------- */
.mv-list {{ list-style: none; margin: .3rem 0 0; padding: 0; }}
.mv-list li {{ display: flex; align-items: center; gap: .75rem; padding: .6rem .15rem; }}
.mv-list li + li {{ border-top: 1px solid var(--mv-line); }}
.mv-list .t {{ flex: 1; min-width: 0; }}
.mv-list .t b {{ display: block; font-weight: 600; font-size: 14px; color: var(--mv-ink); }}
.mv-list .t span {{ display: block; font-size: 13px; color: var(--mv-muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
.mv-list .r {{ font-size: 12.5px; color: var(--mv-faint); font-variant-numeric: tabular-nums; white-space: nowrap; }}

/* ---------- Sidebar ---------- */
.mv-brand {{ display: flex; align-items: center; gap: .6rem; padding: 0 .3rem 1.2rem; margin-top: -2.85rem; position: relative; z-index: 1; width: fit-content; }}
.mv-brand span {{ font-size: 16px; font-weight: 650; letter-spacing: -0.015em; color: var(--mv-ink); }}
.mv-navhead {{ font-size: 12px; font-weight: 600; color: var(--mv-muted); padding: 0 .65rem .25rem; margin: 0; }}
.mv-user {{ display: flex; align-items: center; gap: .7rem; padding: .85rem .3rem .35rem; border-top: 1px solid var(--mv-line); margin-top: .9rem; }}
.mv-avatar {{ width: 34px; height: 34px; border-radius: 50%; display: grid; place-items: center; flex-shrink: 0;
  background: linear-gradient(#8e8e93, #636366); color: #fff; font-size: 12.5px; font-weight: 600; }}
.mv-user .who b {{ display: block; font-size: 14px; font-weight: 600; color: var(--mv-ink); line-height: 1.2; }}
.mv-user .who span {{ display: block; font-size: 12.5px; color: var(--mv-muted); }}
.mv-meta {{ font-size: 12px; color: var(--mv-muted); display: flex; align-items: center; gap: .35rem; padding: .15rem .3rem; }}

/* Sidebar navigation: a radio group restyled as a source list with a selection pill */
[data-testid="stSidebar"] [data-testid="stRadio"] > [data-testid="stWidgetLabel"] {{ display: none; }}
[data-testid="stSidebar"] [data-testid="stElementContainer"]:has([data-testid="stRadio"]),
[data-testid="stSidebar"] [data-testid="stRadio"] {{ width: 100% !important; }}
[data-testid="stSidebar"] [data-testid="stRadioGroup"] {{ gap: 2px; width: 100%; }}
[data-testid="stSidebar"] [data-testid="stRadioGroup"] > div {{ width: 100%; }}
[data-testid="stSidebar"] [data-testid="stRadioOption"] {{
  width: 100%; margin: 0; min-height: 36px; padding: 0 .6rem; border-radius: 10px;
  display: flex; align-items: center; transition: background-color .15s ease; cursor: pointer;
}}
[data-testid="stSidebar"] [data-testid="stRadioOption"] > div > div:first-child {{ display: none; }}
[data-testid="stSidebar"] [data-testid="stRadioOption"]:hover {{ background: var(--mv-hover); }}
[data-testid="stSidebar"] [data-testid="stRadioOption"][data-selected="true"] {{ background: var(--mv-select); }}
[data-testid="stSidebar"] [data-testid="stRadioOption"] p {{ font-size: 14px; color: var(--mv-ink); display: flex; align-items: center; gap: .6rem; }}
[data-testid="stSidebar"] [data-testid="stRadioOption"][data-selected="true"] p {{ font-weight: 600; }}
[data-testid="stSidebar"] [data-testid="stRadioOption"] p::before {{
  content: ""; width: 19px; height: 19px; flex-shrink: 0; background-color: var(--mv-tint-text);
  -webkit-mask-repeat: no-repeat; mask-repeat: no-repeat; -webkit-mask-position: center; mask-position: center;
  -webkit-mask-size: contain; mask-size: contain;
}}
/* Sidebar collapse / expand buttons use Phosphor SidebarSimple, like Astera */
[data-testid="stSidebarCollapseButton"] [data-testid="stIconMaterial"],
[data-testid="stExpandSidebarButton"] [data-testid="stIconMaterial"] {{
  font-size: 0 !important; width: 18px; height: 18px; display: inline-block; background-color: var(--mv-muted);
  -webkit-mask: {icons.mask_url("sidebar-simple")} no-repeat center / contain; mask: {icons.mask_url("sidebar-simple")} no-repeat center / contain;
}}

/* ---------- Controls ---------- */
.stApp button[kind] {{ font-weight: 600; transition: transform .2s var(--mv-ease), background-color .2s, opacity .2s; }}
.stApp button[kind]:active {{ transform: scale(.96); }}
.stApp button[data-testid^="stBaseButton-primary"] {{ background: var(--mv-tint); border: none; color: #fff; }}
.stApp button[data-testid^="stBaseButton-primary"]:hover {{ background: var(--mv-tint-hover); color: #fff; }}
.stApp button[data-testid^="stBaseButton-secondary"] {{ background: var(--mv-sunken); border: none; color: var(--mv-ink); }}
.stApp button[data-testid^="stBaseButton-secondary"]:hover {{ background: var(--mv-line); color: var(--mv-ink); }}
.stApp button:disabled {{ opacity: .4; }}

/* Inputs: quiet sunken fills, Apple focus ring */
.stApp [data-baseweb="input"], .stApp [data-baseweb="textarea"], .stApp [data-baseweb="select"] > div,
.stApp [data-testid="stNumberInputContainer"], .stApp [data-testid="stDateInputField"] {{
  background: var(--mv-sunken) !important; border-color: transparent !important; border-radius: 10px !important;
}}
.stApp [data-baseweb="input"]:focus-within, .stApp [data-baseweb="textarea"]:focus-within,
.stApp [data-baseweb="select"] > div:focus-within {{
  box-shadow: 0 0 0 3px color-mix(in srgb, var(--mv-tint) 45%, transparent) !important;
}}
.stApp [data-testid="stWidgetLabel"] p {{ font-size: 13px; font-weight: 500; color: var(--mv-muted); }}

/* Segmented control: sunken track, raised white thumb (iOS) */
.stApp [data-testid="stButtonGroup"] [role="radiogroup"] {{ background: var(--mv-sunken); padding: 3px; border-radius: 11px;
  gap: 0; display: inline-flex; width: auto; }}
.stApp button[data-variant="segmented_control"] {{ background: transparent !important; border: none !important;
  border-radius: 9px !important; min-height: 30px; padding: 0 1rem; box-shadow: none !important;
  transition: background-color .2s var(--mv-ease), box-shadow .2s var(--mv-ease); }}
.stApp button[data-variant="segmented_control"] p {{ color: var(--mv-muted) !important; font-weight: 500; font-size: 13.5px; }}
.stApp button[data-variant="segmented_control"]:hover p {{ color: var(--mv-ink) !important; }}
.stApp button[data-variant="segmented_control"][data-selected="true"] {{ background: var(--mv-raised) !important;
  box-shadow: {t['thumb_shadow']} !important; }}
.stApp button[data-variant="segmented_control"][data-selected="true"] p {{ color: var(--mv-ink) !important; font-weight: 600; }}

/* Alerts, expanders, tables */
.stApp [data-testid="stAlert"] > div {{ border-radius: 14px; border: none; }}
.stApp [data-testid="stExpander"] details {{ border-radius: 14px; border: 1px solid var(--mv-line); background: var(--mv-inset); }}
.stApp [data-testid="stExpander"] summary p {{ font-weight: 600; font-size: 14px; }}
.stApp [data-testid="stDataFrame"] {{ border-radius: 14px; overflow: hidden; }}
.stApp [data-testid="stCheckbox"] p {{ font-size: 14px; }}
.stApp hr {{ border-color: var(--mv-line); margin: 1rem 0; }}
.stApp [data-testid="stVegaLiteChart"] {{ background: transparent; }}

/* ---------- Footer status bar ---------- */
.mv-footer {{ display: flex; flex-wrap: wrap; align-items: center; gap: .45rem 1.4rem; margin-top: 2.2rem;
  padding-top: .9rem; border-top: 1px solid var(--mv-line); font-size: 12.5px; color: var(--mv-muted);
  font-variant-numeric: tabular-nums; }}
.mv-footer span {{ display: inline-flex; align-items: center; gap: .35rem; }}
.mv-footer .ok svg {{ color: var(--mv-ok-dot); }} .mv-footer .fail svg {{ color: var(--mv-fail-dot); }}

/* ---------- Login ---------- */
.mv-hero {{ text-align: center; padding: 2.5rem 0 1.4rem; animation: mv-rise .55s var(--mv-ease) both; }}
.mv-hero svg {{ filter: drop-shadow(0 10px 24px rgb(0 95 214 / 0.35)); }}
.mv-hero .mv-hero-title {{ font-size: 34px; line-height: 1.15; font-weight: 700; letter-spacing: -0.025em; margin: .9rem 0 .25rem; color: var(--mv-ink); }}
.mv-hero p {{ color: var(--mv-muted); margin: 0; font-size: 15.5px; }}
.mv-trust {{ display: flex; justify-content: center; flex-wrap: wrap; gap: .4rem 1.1rem; margin-top: 1rem; font-size: 12.5px; color: var(--mv-muted); }}
.mv-trust span {{ display: inline-flex; align-items: center; gap: .3rem; }}

/* ---------- Accessibility: reduce motion / transparency ---------- */
@media (prefers-reduced-motion: reduce) {{
  .stApp *, .stApp::before, .stApp::after {{ animation-duration: .01ms !important; animation-iteration-count: 1 !important; transition-duration: .01ms !important; }}
}}
@media (prefers-reduced-transparency: reduce) {{
  .stApp [class*="st-key-card_"], .stApp [data-testid="stForm"], .mv-kpis, .mv-tile {{ background: var(--mv-surface) !important; backdrop-filter: none !important; }}
  [data-testid="stSidebar"] > div:first-child {{ background: var(--mv-surface); backdrop-filter: none; }}
}}
</style>
"""
    st.html(css)


# ---------------------------------------------------------------------------
# Components (all return/emit escaped HTML)
# ---------------------------------------------------------------------------
def _md(html: str) -> None:
    st.markdown(html, unsafe_allow_html=True)


def page_header(title: str, description: str = "", accessory: str = "") -> None:
    """iOS large title + muted description. `accessory` is trusted HTML (e.g. a badge)."""
    desc = f'<p class="mv-desc">{escape(description)}</p>' if description else ""
    _md(f'<header class="mv-header"><div><div class="mv-header-row"><h1 class="mv-title">{escape(title)}</h1>'
        f'{accessory}</div>{desc}</div></header>')


def section(title: str, subtitle: str = "") -> None:
    sub = f'<p class="mv-sub">{escape(subtitle)}</p>' if subtitle else ""
    _md(f'<div style="margin:1.2rem 0 .7rem"><div class="mv-section" role="heading" aria-level="2">{escape(title)}</div>{sub}</div>')


def badge(status: str, label: str, plain: bool = False) -> str:
    """status: ok | run | fail | warn | neutral. Returns HTML."""
    ico = {"ok": "ok", "run": "run", "fail": "fail", "warn": "warn", "neutral": "neutral"}.get(status, "neutral")
    return f'<span class="mv-badge {status}{" plain" if plain else ""}">{icon(ico, 14)}{escape(label)}</span>'


def banner(kind: str, lead: str, text: str = "") -> None:
    """kind: warn | fail | ok | info. Lead sentence in bold, then plain words."""
    ico = {"warn": "warn", "fail": "fail", "ok": "ok", "info": "info"}[kind]
    _md(f'<div class="mv-banner {kind}" role="status"><span class="i">{icon(ico, 18)}</span>'
        f'<div><b>{escape(lead)}</b> {escape(text)}</div></div>')


def kpi_strip(tiles: list) -> None:
    """tiles: [{"label", "value", "note"?, "tone"?: ok|warn|fail, "flag"?: bool}]"""
    cells = []
    for tl in tiles:
        flag = f'<span class="mv-ico-warn" title="Needs attention">{icon("warn", 13)}</span>' if tl.get("flag") else ""
        note = ""
        if tl.get("note"):
            note = f'<dd class="n {tl.get("tone", "")}">{escape(str(tl["note"]))}</dd>'
        cells.append(f'<div class="mv-kpi"><dt>{escape(tl["label"])}{flag}</dt>'
                     f'<dd class="v">{escape(str(tl["value"]))}</dd>{note}</div>')
    _md(f'<dl class="mv-kpis" style="--n:{len(tiles)}">{"".join(cells)}</dl>')


def status_tiles(tiles: list) -> None:
    """tiles: [{"name", "status", "label", "sub", "sub_tone"?}]"""
    out = []
    for i, tl in enumerate(tiles):
        tone = tl.get("sub_tone", "")
        out.append(
            f'<div class="mv-tile {"fail" if tl["status"] == "fail" else ""}" style="animation-delay:{i * 40}ms">'
            f'<div class="top"><span class="name">{escape(tl["name"])}</span>{badge(tl["status"], tl["label"])}</div>'
            f'<div class="sub {tone}">{escape(tl["sub"])}</div></div>')
    _md(f'<div class="mv-tiles">{"".join(out)}</div>')


def activity_list(items: list) -> None:
    """items: [{"status", "title", "sub", "right"}]"""
    colors = {"ok": "ok-dot", "fail": "fail-dot", "warn": "warn-dot", "run": "run-dot"}
    rows = []
    for i in items:
        color = colors.get(i["status"], "faint")
        glyph = icon(i["status"] if i["status"] in _ICONS else "neutral", 16)
        rows.append(f'<li><span style="display:inline-flex;color:var(--mv-{color})">{glyph}</span>'
                    f'<span class="t"><b>{escape(i["title"])}</b><span>{escape(i["sub"])}</span></span>'
                    f'<span class="r">{escape(i["right"])}</span></li>')
    _md(f'<ul class="mv-list">{"".join(rows)}</ul>')


def card(name: str):
    """A glass card container. Usage: `with ui.card("records"): ...`"""
    return st.container(border=True, key=f"card_{name}")


def card_header(title: str, subtitle: str = "", accessory: str = "") -> None:
    sub = f'<p class="mv-sub">{escape(subtitle)}</p>' if subtitle else ""
    _md(f'<div style="display:flex;justify-content:space-between;align-items:flex-start;gap:.75rem;margin-bottom:.35rem">'
        f'<div><div class="mv-section" role="heading" aria-level="3">{escape(title)}</div>{sub}</div>{accessory}</div>')


def nav_icons(names: list) -> None:
    """Phosphor icons for the sidebar navigation: outline, filled when selected (like Astera / iOS)."""
    row = '[data-testid="stSidebar"] [data-testid="stRadioGroup"] > div:nth-child({i}) [data-testid="stRadioOption"]'
    rules = []
    for i, name in enumerate(names, 1):
        sel = row.format(i=i)
        for suffix, weight in (("", "regular"), ('[data-selected="true"]', "fill")):
            url = icons.mask_url(name, weight)
            rules.append(f"{sel}{suffix} p::before {{ -webkit-mask-image: {url}; mask-image: {url}; }}")
    st.html("<style>" + "\n".join(rules) + "</style>")


def sidebar_brand() -> None:
    _md(f'<div class="mv-brand">{logo_mark(28)}<span>{escape(config.APP_NAME)}</span></div>')


def sidebar_user(username: str, role_label: str) -> None:
    initials = "".join(p[0] for p in username.replace("_", " ").replace(".", " ").split()[:2]).upper() or "?"
    _md(f'<div class="mv-user"><span class="mv-avatar">{escape(initials)}</span>'
        f'<span class="who" style="min-width:0"><b>{escape(username)}</b><span>{escape(role_label)}</span></span></div>')


def sidebar_meta(text: str, ico: str = "lock") -> None:
    _md(f'<div class="mv-meta">{icon(ico, 13)}{escape(text)}</div>')


def login_hero() -> None:
    _md(f'<div class="mv-hero">{logo_mark(64)}<div class="mv-hero-title">{escape(config.APP_NAME)}</div>'
        f'<p>{escape(config.APP_TAGLINE)}</p></div>')


def trust_row(items: list) -> None:
    _md('<div class="mv-trust">' + "".join(f'<span>{icon("lock", 12)}{escape(x)}</span>' for x in items) + "</div>")


def footer_bar(healthy: bool, uptime: str, last_sync: str, last_backup: str, refreshed: str) -> None:
    db_state = (f'<span class="ok">{icon("ok", 13)}Database online</span>' if healthy
                else f'<span class="fail">{icon("fail", 13)}Database unavailable</span>')
    _md(f'<footer class="mv-footer">{db_state}'
        f'<span>{icon("clock", 13)}Uptime {escape(uptime)}</span>'
        f'<span>Last sync {escape(last_sync)}</span>'
        f'<span>Last backup {escape(last_backup)}</span>'
        f'<span>Page refreshed {escape(refreshed)}</span></footer>')


# ---------------------------------------------------------------------------
# Altair chart theme (mirrors the tokens; charts sit inside glass cards)
# ---------------------------------------------------------------------------
def chart_config(chart):
    t = tokens()
    return (chart
            .configure(background="transparent", font=FONT)
            .configure_view(stroke=None)
            .configure_axis(labelColor=t["muted"], titleColor=t["muted"], labelFontSize=12, titleFontSize=12,
                            titleFontWeight=500, gridColor=t["line"], domain=False, ticks=False, labelPadding=6)
            .configure_legend(labelColor=t["muted"], titleColor=t["muted"], labelFontSize=12, titleFontSize=12,
                              symbolType="circle", symbolSize=90, orient="top", direction="horizontal", title=None))
