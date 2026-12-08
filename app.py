"""Sahulat – Your Services, Made Simple.

Professional Streamlit service-booking marketplace.

Prices are clearly labelled synthetic student-project assumptions, not official
Sahulat prices. Booking records are appended to safe local CSV storage.
"""

from __future__ import annotations

import html
import sys
import uuid
from datetime import date, time, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Dict, List

import streamlit as st

# Reliable source imports when Streamlit is launched from any working directory,
# from a parent repository directory, or from project root.
PROJECT_ROOT = Path(__file__).resolve().parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.booking import (  # noqa: E402
    CSV_PATH,
    CURRENCY,
    SERVICE_PRICES,
    Booking,
    BookingCostEstimator,
    BookingRepository,
    BookingStorageError,
    KARACHI_AREAS,
    ValidationError,
    cancellation_points_deduction,
    customer_identifier,
    parse_appointment,
    reward_points_balance,
    reward_points_for_amount,
    validate_area,
    validate_customer_name,
    validate_mobile_number,
    validate_quantity,
    validate_service,
)


PAGES = ["Home", "Services", "Book Now", "My Bookings", "About"]
SERVICE_DETAILS: Dict[str, Dict[str, str]] = {
    "Home Cleaning": {
        "description": "Cleaning for rooms, kitchens, bathrooms, and everyday home spaces.",
        "icon": "🧹",
        "category": "Home Services",
    },
    "Plumbing": {
        "description": "Leak repairs, tap fixing, pipe fitting, and basic plumbing assistance.",
        "icon": "🔧",
        "category": "Home Repair",
    },
    "Electrician": {
        "description": "Wiring checks, switch repairs, fan installation, and electrical assistance.",
        "icon": "⚡",
        "category": "Home Repair",
    },
    "AC Repair": {
        "description": "Air-conditioner servicing, cleaning, inspection, and basic repair support.",
        "icon": "❄️",
        "category": "Home Repair",
    },
    "Home Tuition": {
        "description": "At-home learning support for school subjects and concept explanation.",
        "icon": "📚",
        "category": "Education Services",
    },
}
DEFAULT_SERVICE = next(iter(SERVICE_PRICES))

CSS = """
<style>
:root {
    --sa-green: #0B5D3B;
    --sa-green-dark: #074A30;
    --sa-green-light: #E6F4EA;
    --sa-green-soft: #F1F8F3;
    --sa-orange: #F97316;
    --sa-orange-soft: #FFF3E8;
    --sa-ink: #13251D;
    --sa-muted: #5D6D64;
    --sa-border: #DCE7DF;
    --sa-white: #FFFFFF;
    --sa-bg: #F6F9F7;
    --sa-shadow: 0 12px 32px rgba(17, 53, 36, .08);
    --sa-radius: 20px;
}

.stApp { background: var(--sa-bg); color: var(--sa-ink); }
.block-container { max-width: 1180px; padding-top: 1.4rem; padding-bottom: 3rem; }
h1, h2, h3, h4 { color: var(--sa-green-dark); letter-spacing: -.025em; }
p, label { line-height: 1.55; }
a { color: var(--sa-green); }

/* Brand + navigation */
.sa-brand { display:flex; align-items:center; gap:.7rem; margin-bottom:1rem; }
.sa-logo {
    width:44px; height:44px; border-radius:14px; display:inline-flex;
    align-items:center; justify-content:center; background:var(--sa-green);
    color:#fff; font-weight:900; font-size:1.25rem; box-shadow:0 8px 20px rgba(11,93,59,.22);
}
.sa-wordmark { font-size:1.35rem; line-height:1.05; font-weight:900; color:var(--sa-green-dark); }
.sa-wordmark small { display:block; color:var(--sa-muted); font-size:.68rem; font-weight:600; letter-spacing:.08em; margin-top:.25rem; }
section[data-testid="stSidebar"] { background:var(--sa-white); border-right:1px solid var(--sa-border); }
section[data-testid="stSidebar"] .block-container { padding-top:1.5rem; }
.sa-sidebar-note { background:var(--sa-green-soft); border-radius:14px; padding:.9rem; color:var(--sa-green-dark); font-size:.83rem; }

/* Buttons + inputs */
.stButton > button, .stFormSubmitButton > button {
    border-radius:12px !important; min-height:2.85rem !important; font-weight:750 !important;
    border:1px solid var(--sa-green) !important; background:var(--sa-green) !important;
    color:#fff !important; box-shadow:0 5px 14px rgba(11,93,59,.16) !important;
    transition:transform .15s ease, background .15s ease, box-shadow .15s ease !important;
}
.stButton > button:hover, .stFormSubmitButton > button:hover {
    background:var(--sa-green-dark) !important; border-color:var(--sa-green-dark) !important;
    transform:translateY(-1px); box-shadow:0 8px 20px rgba(11,93,59,.22) !important;
}
.stButton > button:focus-visible, .stFormSubmitButton > button:focus-visible {
    outline:3px solid rgba(249,115,22,.45) !important; outline-offset:2px;
}
/* Readable form text in both light and dark Streamlit themes. */
.stTextInput input,
.stTextArea textarea,
.stNumberInput input,
.stNumberInput input[type="number"],
.stSelectbox input,
.stSelectbox div[data-baseweb="select"] > div,
.stSelectbox div[data-baseweb="select"] div[value],
.stSelectbox [data-baseweb="select"] [role="combobox"],
.stMultiSelect input,
.stMultiSelect [data-baseweb="select"] input,
.stMultiSelect [data-baseweb="select"] > div,
.stMultiSelect [data-baseweb="select"] div[value],
.stMultiSelect [data-baseweb="tag"],
.stDateInput input,
.stTimeInput input,
.stTimeInput [data-testid="stTimeInputTimeDisplay"],
[data-testid="stTextInput"] input,
[data-testid="stTextArea"] textarea,
[data-testid="stNumberInputField"],
[data-testid="stDateInputField"],
[data-testid="stTimeInputTimeDisplay"],
[data-baseweb="input"] input,
[data-baseweb="base-input"] input,
[data-baseweb="textarea"] textarea,
[data-baseweb="select"] input,
[data-baseweb="select"] div[value],
input[type="text"],
input[type="number"],
input[type="search"],
input[type="email"],
input[type="tel"],
input[type="password"],
input[type="date"],
input[type="time"],
input[type="datetime-local"],
textarea,
select {
    color: #1F2937 !important;
    -webkit-text-fill-color: #1F2937 !important;
    caret-color: #1F2937 !important;
    opacity: 1 !important;
    filter: none !important;
    -webkit-filter: none !important;
    backdrop-filter: none !important;
    -webkit-backdrop-filter: none !important;
    text-shadow: none !important;
    -webkit-text-stroke: 0 !important;
    mix-blend-mode: normal !important;
    letter-spacing: normal !important;
    word-spacing: normal !important;
    text-rendering: optimizeLegibility !important;
    -webkit-font-smoothing: subpixel-antialiased !important;
    -moz-osx-font-smoothing: auto !important;
    color-scheme: light !important;
}

/* Keep every form field on a readable light background. */
[data-testid="stTextInputRootElement"],
[data-testid="stTextAreaRootElement"],
[data-testid="stNumberInputContainer"],
[data-testid="stNumberInput"],
.stTextInput input,
.stTextInput [data-baseweb="input"],
.stTextInput [data-baseweb="base-input"],
.stTextArea textarea,
.stTextArea [data-baseweb="textarea"],
.stTextArea [data-baseweb="base-input"],
[data-testid="stTextAreaRootElement"],
.stNumberInput input,
.stNumberInput [data-baseweb="input"],
.stNumberInput [data-baseweb="base-input"],
[data-testid="stNumberInputContainer"],
[data-testid="stNumberInput"],
[data-testid="stNumberInputField"],
.stSelectbox div[data-baseweb="select"],
.stSelectbox div[data-baseweb="select"] > div,
.stSelectbox div[data-baseweb="select"] div[value],
.stMultiSelect [data-baseweb="select"],
.stMultiSelect [data-baseweb="select"] > div,
.stMultiSelect [data-baseweb="select"] div[value],
.stDateInput [data-baseweb="input"],
.stDateInput [data-baseweb="base-input"],
.stDateInput [data-baseweb="input"] > div,
.stDateInput [data-baseweb="base-input"] > div,
.stDateInput input,
.stTimeInput [data-baseweb="select"],
.stTimeInput [data-baseweb="select"] > div,
.stTimeInput [data-testid="stTimeInputTimeDisplay"],
.stTimeInput input,
input[type="text"],
input[type="number"],
input[type="search"],
input[type="email"],
input[type="tel"],
input[type="password"],
input[type="date"],
input[type="time"],
input[type="datetime-local"],
textarea,
select {
    background-color: #FFFFFF !important;
    background-image: none !important;
    color-scheme: light !important;
}

.stTextArea textarea { background: #FFFFFF !important; }

/* Placeholders must remain readable on white fields. */
.stTextInput input::placeholder,
.stTextArea textarea::placeholder,
.stNumberInput input::placeholder,
.stDateInput input::placeholder,
.stTimeInput input::placeholder,
.stSelectbox input::placeholder,
[data-baseweb="input"] input::placeholder,
[data-baseweb="base-input"] input::placeholder,
[data-baseweb="textarea"] textarea::placeholder,
[data-baseweb="select"] input::placeholder,
input::placeholder,
textarea::placeholder,
input::-webkit-input-placeholder,
textarea::-webkit-input-placeholder {
    color: var(--sa-muted, #5D6D64) !important;
    -webkit-text-fill-color: var(--sa-muted, #5D6D64) !important;
    opacity: 1 !important;
    filter: none !important;
    text-shadow: none !important;
    -webkit-text-stroke: 0 !important;
    letter-spacing: normal !important;
    word-spacing: normal !important;
    mix-blend-mode: normal !important;
}
input::-moz-placeholder,
textarea::-moz-placeholder {
    color: var(--sa-muted, #5D6D64) !important;
    -webkit-text-fill-color: var(--sa-muted, #5D6D64) !important;
    opacity: 1 !important;
    filter: none !important;
    text-shadow: none !important;
    letter-spacing: normal !important;
    word-spacing: normal !important;
}
input::-ms-input-placeholder,
textarea::-ms-input-placeholder,
input:-ms-input-placeholder,
textarea:-ms-input-placeholder {
    color: var(--sa-muted, #5D6D64) !important;
    opacity: 1 !important;
}

/* Native date/time controls + picker indicators. */
input[type="date"]::-webkit-calendar-picker-indicator,
input[type="time"]::-webkit-calendar-picker-indicator,
input[type="datetime-local"]::-webkit-calendar-picker-indicator,
input[type="date"]::-webkit-inner-spin-button,
input[type="time"]::-webkit-inner-spin-button,
input[type="datetime-local"]::-webkit-inner-spin-button {
    opacity: 1 !important;
    filter: none !important;
}
input[type="date"]::-webkit-datetime-edit,
input[type="date"]::-webkit-datetime-edit-text,
input[type="date"]::-webkit-datetime-edit-day-field,
input[type="date"]::-webkit-datetime-edit-month-field,
input[type="date"]::-webkit-datetime-edit-year-field,
input[type="time"]::-webkit-datetime-edit,
input[type="time"]::-webkit-datetime-edit-text,
input[type="time"]::-webkit-datetime-edit-hour-field,
input[type="time"]::-webkit-datetime-edit-minute-field,
input[type="time"]::-webkit-datetime-edit-ampm-field,
input[type="time"]::-webkit-datetime-edit-second-field,
input[type="datetime-local"]::-webkit-datetime-edit,
input[type="datetime-local"]::-webkit-datetime-edit-text,
input[type="datetime-local"]::-webkit-datetime-edit-day-field,
input[type="datetime-local"]::-webkit-datetime-edit-month-field,
input[type="datetime-local"]::-webkit-datetime-edit-year-field,
input[type="datetime-local"]::-webkit-datetime-edit-hour-field,
input[type="datetime-local"]::-webkit-datetime-edit-minute-field,
input[type="datetime-local"]::-webkit-datetime-edit-ampm-field {
    color: #1F2937 !important;
    -webkit-text-fill-color: #1F2937 !important;
    opacity: 1 !important;
}

/* Labels + checkbox/radio text remain dark on the app background. */
.stTextInput label,
.stTextInput label *,
.stTextArea label,
.stTextArea label *,
.stNumberInput label,
.stNumberInput label *,
.stSelectbox label,
.stSelectbox label *,
.stMultiSelect label,
.stMultiSelect label *,
.stDateInput label,
.stDateInput label *,
.stTimeInput label,
.stTimeInput label *,
.stCheckbox label,
.stCheckbox label *,
.stRadio label,
.stRadio label *,
[data-testid="stWidgetLabel"],
[data-testid="stWidgetLabel"] * {
    color: #1F2937 !important;
    -webkit-text-fill-color: #1F2937 !important;
    opacity: 1 !important;
}

/* Dropdown menus: light surface + dark readable options. */
div[data-baseweb="popover"] [data-baseweb="menu"],
div[data-baseweb="popover"] [role="listbox"],
[data-baseweb="menu"],
ul[data-baseweb="menu"],
[data-testid="stSelectboxVirtualDropdown"],
[data-testid="stTimeInputVirtualDropdown"],
[data-testid="stMultiSelectVirtualDropdown"] {
    background-color: #FFFFFF !important;
    color: #1F2937 !important;
    -webkit-text-fill-color: #1F2937 !important;
    opacity: 1 !important;
    filter: none !important;
    backdrop-filter: none !important;
    -webkit-backdrop-filter: none !important;
    text-shadow: none !important;
    color-scheme: light !important;
}
[data-baseweb="menu"] li,
[data-baseweb="menu"] li *,
[role="option"],
[role="option"] *,
li[role="option"],
li[role="option"] *,
select option {
    color: #1F2937 !important;
    -webkit-text-fill-color: #1F2937 !important;
    opacity: 1 !important;
    filter: none !important;
    text-shadow: none !important;
    -webkit-text-stroke: 0 !important;
    letter-spacing: normal !important;
    word-spacing: normal !important;
}
[data-baseweb="menu"] li[role="option"][aria-selected="true"],
[data-baseweb="menu"] li[role="option"][aria-selected="true"] *,
[role="option"][aria-selected="true"],
[role="option"][aria-selected="true"] * {
    color: #1F2937 !important;
    -webkit-text-fill-color: #1F2937 !important;
}
select option {
    background-color: #FFFFFF !important;
    color: #1F2937 !important;
    -webkit-text-fill-color: #1F2937 !important;
}
[data-baseweb="menu"] li[role="option"][aria-selected="true"],
[role="option"][aria-selected="true"] {
    background-color: var(--sa-green-light, #E6F4EA) !important;
}

/* Date + time controls. */
[data-baseweb="calendar"],
[data-baseweb="calendar"] [role="gridcell"],
[data-baseweb="calendar"] [role="gridcell"] *,
[data-baseweb="calendar"] [role="button"],
[data-baseweb="calendar"] [role="button"] *,
[data-baseweb="calendar"] button,
[data-baseweb="calendar"] button *,
[data-baseweb="calendar"] [alt],
[data-baseweb="calendar"] [alt] * {
    color: #1F2937 !important;
    -webkit-text-fill-color: #1F2937 !important;
    opacity: 1 !important;
    filter: none !important;
    text-shadow: none !important;
    -webkit-text-stroke: 0 !important;
}
[data-baseweb="calendar"] {
    background-color: #FFFFFF !important;
    color-scheme: light !important;
    filter: none !important;
    backdrop-filter: none !important;
}
[data-baseweb="calendar"] [role="presentation"]:has([alt="Sunday"]) {
    background-color: #FFFFFF !important;
}
[data-baseweb="calendar"] [role="gridcell"][aria-disabled="true"],
[data-baseweb="calendar"] [role="gridcell"][aria-disabled="true"] *,
[data-baseweb="calendar"] [aria-disabled="true"],
[data-baseweb="calendar"] [aria-disabled="true"] *,
[data-baseweb="calendar"] [disabled],
[data-baseweb="calendar"] [disabled] * {
    color: var(--sa-muted, #5D6D64) !important;
    -webkit-text-fill-color: var(--sa-muted, #5D6D64) !important;
}
[data-baseweb="calendar"] svg,
[data-baseweb="calendar"] svg path,
[data-baseweb="menu"] svg,
[data-baseweb="menu"] svg path,
div[data-baseweb="popover"] svg,
div[data-baseweb="popover"] svg path {
    color: #1F2937;
    fill: currentColor !important;
}
/* Original field sizing/radius remains intact. */
.stTextInput input, .stNumberInput input, .stSelectbox div[data-baseweb="select"] > div {
    border-radius:12px !important; min-height:2.8rem;
}
.stTextInput label, .stNumberInput label, .stSelectbox label,
.stTextArea label, .stDateInput label, .stTimeInput label { font-weight:700 !important; }

/* Hero */
.sa-hero {
    position:relative; overflow:hidden; background:linear-gradient(125deg,#074A30 0%,#0B5D3B 55%,#147A4B 100%);
    color:#fff; border-radius:28px; padding:3rem 3rem 3.2rem; margin-bottom:2rem;
    box-shadow:0 18px 45px rgba(7,74,48,.22);
}
.sa-hero::after {
    content:""; position:absolute; width:320px; height:320px; border-radius:50%;
    right:-90px; top:-120px; background:rgba(255,255,255,.08);
}
.sa-hero::before {
    content:""; position:absolute; width:180px; height:180px; border-radius:50%;
    right:90px; bottom:-130px; background:rgba(249,115,22,.14);
}
.sa-eyebrow {
    display:inline-block; background:rgba(255,255,255,.13); border:1px solid rgba(255,255,255,.2);
    border-radius:999px; padding:.38rem .8rem; color:#fff; font-size:.8rem; font-weight:750; margin-bottom:1rem;
}
.sa-hero h1 { color:#fff; font-size:clamp(2.1rem,5vw,3.5rem); max-width:760px; margin:.2rem 0 .8rem; line-height:1.08; }
.sa-hero p { color:rgba(255,255,255,.9); max-width:700px; font-size:1.08rem; margin:0; }
.sa-hero .sa-hero-note { margin-top:1.4rem; color:rgba(255,255,255,.78); font-size:.83rem; }
.sa-search-hero { margin-top:1.7rem; max-width:760px; }

/* Section headings */
.sa-section-heading { margin:1.8rem 0 1rem; }
.sa-section-heading h2 { margin-bottom:.25rem; font-size:1.55rem; }
.sa-section-heading p { color:var(--sa-muted); margin:0; }

/* Cards */
.sa-grid { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:1rem; margin:1rem 0 1.5rem; }
.sa-service-card, .sa-info-card, .sa-booking-summary, .sa-confirm-card, .sa-booking-card {
    background:var(--sa-white); border:1px solid var(--sa-border); border-radius:var(--sa-radius);
    box-shadow:var(--sa-shadow); padding:1.25rem; height:100%;
}
.sa-service-card { transition:transform .18s ease, box-shadow .18s ease, border-color .18s ease; }
.sa-service-card:hover { transform:translateY(-4px); border-color:#B9D5C4; box-shadow:0 18px 38px rgba(17,53,36,.12); }
.sa-card-top { display:flex; justify-content:space-between; align-items:center; margin-bottom:1rem; }
.sa-icon {
    width:48px; height:48px; border-radius:15px; background:var(--sa-green-soft); color:var(--sa-green);
    display:flex; align-items:center; justify-content:center; font-size:1.45rem;
}
.sa-badge {
    display:inline-block; border-radius:999px; background:var(--sa-orange-soft); color:#B45309;
    font-size:.72rem; font-weight:800; letter-spacing:.02em; padding:.3rem .6rem;
}
.sa-badge-green { background:var(--sa-green-soft); color:var(--sa-green-dark); }
.sa-service-card h3 { margin:.45rem 0 .4rem; font-size:1.13rem; }
.sa-service-card p { color:var(--sa-muted); min-height:3.1rem; font-size:.9rem; }
.sa-price { font-size:1.15rem; font-weight:850; color:var(--sa-green-dark); margin:.75rem 0 1rem; }
.sa-price small { display:block; color:var(--sa-muted); font-weight:500; font-size:.75rem; margin-top:.15rem; }
.sa-muted { color:var(--sa-muted); }
.sa-promo-grid { display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:1rem; margin-top:1rem; }
.sa-info-card { min-height:150px; }
.sa-info-card .sa-icon { margin-bottom:.7rem; }
.sa-info-card h3 { font-size:1.02rem; margin:.25rem 0; }
.sa-info-card p { color:var(--sa-muted); font-size:.88rem; margin:0; }

/* Booking */
.sa-booking-layout { display:grid; grid-template-columns:1.4fr .8fr; gap:1.2rem; align-items:start; }
.sa-booking-summary { position:sticky; top:1rem; }
.sa-booking-summary h3 { margin-top:0; }
.sa-summary-row { display:flex; justify-content:space-between; gap:1rem; padding:.65rem 0; border-bottom:1px solid var(--sa-border); }
.sa-summary-row:last-child { border-bottom:0; }
.sa-summary-row span { color:var(--sa-muted); }
.sa-summary-row strong { text-align:right; }
.sa-total { font-size:1.2rem; color:var(--sa-green-dark); }
.sa-review-card { background:var(--sa-white); border:1px solid var(--sa-border); border-radius:var(--sa-radius); padding:1.4rem; box-shadow:var(--sa-shadow); }
.sa-review-head { display:flex; gap:.85rem; align-items:center; margin-bottom:1rem; }
.sa-review-head h3 { margin:0; }
.sa-confirm-card { background:var(--sa-green-soft); border-color:#C8E2D1; }
.sa-confirm-banner { text-align:center; padding:1.2rem 0; }
.sa-confirm-icon { width:62px; height:62px; border-radius:50%; background:var(--sa-green); color:#fff; font-size:1.8rem; display:flex; align-items:center; justify-content:center; margin:0 auto .8rem; }

/* History */
.sa-booking-list { display:grid; gap:1rem; margin-top:1rem; }
.sa-booking-card { display:flex; justify-content:space-between; gap:1rem; align-items:center; }
.sa-booking-card h3 { margin:.2rem 0 .3rem; font-size:1.05rem; }
.sa-booking-card p { color:var(--sa-muted); margin:.15rem 0; font-size:.88rem; }
.sa-booking-amount { font-size:1.25rem; font-weight:850; color:var(--sa-green-dark); white-space:nowrap; }
.sa-empty { text-align:center; padding:2.5rem 1.5rem; background:#fff; border:1px dashed #BDD0C4; border-radius:20px; }
.sa-empty .sa-icon { margin:0 auto .8rem; }
.sa-empty h3 { margin-bottom:.4rem; }
.sa-empty p { color:var(--sa-muted); max-width:480px; margin:0 auto 1rem; }

/* My Bookings metrics: sharp, high-contrast dark text on the light app background. */
.stMetric,
.stMetric *,
[data-testid="stMetric"],
[data-testid="stMetric"] *,
[data-testid="stMetricLabel"],
[data-testid="stMetricLabel"] *,
[data-testid="stMetricValue"],
[data-testid="stMetricValue"] * {
    color: var(--sa-ink, #13251D) !important;
    -webkit-text-fill-color: var(--sa-ink, #13251D) !important;
    opacity: 1 !important;
    filter: none !important;
    -webkit-filter: none !important;
    backdrop-filter: none !important;
    -webkit-backdrop-filter: none !important;
    text-shadow: none !important;
    -webkit-text-stroke: 0 !important;
    -webkit-text-stroke-width: 0 !important;
    -webkit-text-stroke-color: var(--sa-ink, #13251D) !important;
    mix-blend-mode: normal !important;
    letter-spacing: normal !important;
    word-spacing: normal !important;
    text-rendering: optimizeLegibility !important;
    -webkit-font-smoothing: antialiased !important;
    -moz-osx-font-smoothing: grayscale !important;
    visibility: visible !important;
    color-scheme: light !important;
}

/* Footer */
.sa-footer { margin-top:3rem; padding-top:1.4rem; border-top:1px solid var(--sa-border); color:var(--sa-muted); }
.sa-footer-grid { display:grid; grid-template-columns:1.4fr 1fr 1fr; gap:1rem; }
.sa-footer h4 { margin-bottom:.4rem; color:var(--sa-green-dark); }
.sa-footer p { margin:.25rem 0; font-size:.85rem; }
.sa-footer-bottom { margin-top:1rem; font-size:.78rem; text-align:center; }

/* Responsive */
@media (max-width: 900px) {
    .sa-grid, .sa-promo-grid { grid-template-columns:repeat(2,minmax(0,1fr)); }
    .sa-booking-layout { grid-template-columns:1fr; }
    .sa-booking-summary { position:static; }
    .sa-footer-grid { grid-template-columns:1fr 1fr; }
}
@media (max-width: 640px) {
    .block-container { padding-left:.8rem; padding-right:.8rem; }
    .sa-hero { padding:1.7rem 1.25rem 1.9rem; border-radius:22px; }
    .sa-grid, .sa-promo-grid, .sa-footer-grid { grid-template-columns:1fr; }
    .sa-service-card p { min-height:0; }
    .sa-booking-card { align-items:flex-start; flex-direction:column; }
    .sa-booking-amount { white-space:normal; }
    .sa-summary-row { align-items:flex-start; }
    .stButton > button { width:100%; }
}
</style>
"""


def _esc(value: object) -> str:
    """HTML-escape dynamic content for safe rendering."""
    return html.escape(str(value if value is not None else ""))


def format_money(amount: Decimal) -> str:
    """Format a Decimal amount in PKR."""
    return f"{CURRENCY} {amount:,.2f}"


def service_details(service_name: str) -> Dict[str, str]:
    """Return safe presentation details for a configured service."""
    return SERVICE_DETAILS.get(
        service_name,
        {
            "description": "Clearly labelled sample service for this student-project booking workflow.",
            "icon": "🧰",
            "category": "General Services",
        },
    )


def filter_services(query: str, category: str = "All") -> List[str]:
    """Filter configured services by text + category without changing pricing."""
    needle = query.strip().lower() if isinstance(query, str) else ""
    selected_category = category.strip() if isinstance(category, str) else "All"
    matches: List[str] = []
    for service_name in SERVICE_PRICES:
        details = service_details(service_name)
        haystack = " ".join(
            (service_name, details["description"], details["category"])
        ).lower()
        if needle and needle not in haystack:
            continue
        if selected_category not in ("", "All") and details["category"] != selected_category:
            continue
        matches.append(service_name)
    return matches


def render_brand() -> None:
    st.markdown(
        """
        <div class="sa-brand">
            <div class="sa-logo" aria-hidden="true">S</div>
            <div class="sa-wordmark">Sahulat<small>YOUR SERVICES, MADE SIMPLE</small></div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_service_card(service_name: str, unit_price: Decimal, key_prefix: str) -> None:
    """Render one configured service + actual booking action."""
    details = service_details(service_name)
    st.markdown(
        f"""
        <div class="sa-service-card">
            <div class="sa-card-top">
                <div class="sa-icon" aria-hidden="true">{_esc(details['icon'])}</div>
                <span class="sa-badge">{_esc(details['category'])}</span>
            </div>
            <h3>{_esc(service_name)}</h3>
            <p>{_esc(details['description'])}</p>
            <div class="sa-price">
                {_esc(format_money(unit_price))}
                <small>Illustrative sample unit price · not an official Sahulat price</small>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if st.button("Book Now", key=f"{key_prefix}_{service_name}", use_container_width=True):
        st.session_state.page = "Book Now"
        st.session_state.booking_service = service_name
        st.session_state.booking_step = "form"
        st.session_state.confirmed_booking = None
        st.rerun()


def render_service_catalog(
    query: str = "",
    category: str = "All",
    key_prefix: str = "services",
) -> None:
    """Render searchable/filterable marketplace cards."""
    service_names = filter_services(query, category)
    if not service_names:
        st.markdown(
            """
            <div class="sa-empty">
                <div class="sa-icon" aria-hidden="true">🔍</div>
                <h3>No matching services</h3>
                <p>Try another search word or choose “All” categories. No services have been invented.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return
    for start in range(0, len(service_names), 3):
        columns = st.columns(3, gap="medium")
        for column, service_name in zip(columns, service_names[start : start + 3]):
            with column:
                render_service_card(
                    service_name,
                    Decimal(str(SERVICE_PRICES[service_name])),
                    key_prefix=f"{key_prefix}_{start}",
                )


def render_home() -> None:
    """Professional marketplace homepage."""
    st.markdown(
        """
        <section class="sa-hero">
            <span class="sa-eyebrow">Sahulat • Karachi service booking</span>
            <h1>Your Everyday Services,<br/>One Simple App.</h1>
            <p>
                Discover clearly explained services, see transparent illustrative estimates,
                review every detail, and confirm a synthetic booking in just a few simple steps.
            </p>
            <div class="sa-hero-note">Sample pricing for student-project demonstration · No invented availability or official policies</div>
        </section>
        """,
        unsafe_allow_html=True,
    )
    st.markdown(
        """
        <div class="sa-search-hero"></div>
        """,
        unsafe_allow_html=True,
    )
    query = st.text_input(
        "Find services",
        placeholder="Search services, descriptions, or categories…",
        key="home_search",
        label_visibility="collapsed",
    )
    st.caption("Search available sample services and choose a booking action.")

    st.markdown(
        """
        <div class="sa-section-heading">
            <h2>Explore service categories</h2>
            <p>Simple, clearly labelled services for a smooth first-time customer experience.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    render_service_catalog(query=query, key_prefix="home")

    st.markdown(
        """
        <div class="sa-section-heading">
            <h2>Why book with Sahulat?</h2>
            <p>A complete workflow without unnecessary complexity.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    promotions = [
        ("✓", "Validated bookings", "Required fields and quantities are checked before saving."),
        ("◫", "Clear cost breakdown", "See unit sample price, quantity, and PKR estimated total."),
        ("▣", "Confirmation you can trust", "Success appears only after a record is actually saved."),
        ("↺", "Saved booking history", "Reload confirmed synthetic bookings from your CSV records."),
        ("⌁", "Review before confirming", "Check all booking details before final submission."),
        ("☾", "Responsive experience", "A clean layout for laptop, tablet, and mobile screens."),
    ]
    for start in range(0, len(promotions), 3):
        columns = st.columns(3, gap="medium")
        for column, (icon, title, description) in zip(columns, promotions[start : start + 3]):
            with column:
                st.markdown(
                    f"""
                    <div class="sa-info-card">
                        <div class="sa-icon" aria-hidden="true">{_esc(icon)}</div>
                        <h3>{_esc(title)}</h3><p>{_esc(description)}</p>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )


def render_services() -> None:
    """Searchable marketplace service directory."""
    st.markdown(
        """
        <div class="sa-section-heading">
            <h2>Services marketplace</h2>
            <p>Browse available sample services, prices, categories, and booking actions.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    query = st.text_input(
        "Search services",
        placeholder="Search service name or description…",
        key="services_search",
    )
    categories = ["All"] + sorted({service_details(name)["category"] for name in SERVICE_PRICES})
    category = st.selectbox("Category", categories, key="services_category")
    render_service_catalog(query=query, category=category, key_prefix="directory")


def render_confirmation(booking: Booking) -> None:
    """Show exact success only after actual saved booking persistence."""
    details = service_details(booking.service)
    st.success("Your booking has been successfully confirmed!")
    st.markdown(
        f"""
        <div class="sa-confirm-card sa-confirm-banner">
            <div class="sa-confirm-icon" aria-hidden="true">✓</div>
            <h3>Booking Confirmation</h3>
            <p class="sa-muted">Booking ID <strong>{_esc(booking.booking_id)}</strong></p>
            <span class="sa-badge sa-badge-green">{_esc(booking.status)}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
    left, right = st.columns(2, gap="medium")
    with left:
        st.markdown(
            f"""
            <div class="sa-review-card">
                <div class="sa-review-head"><div class="sa-icon" aria-hidden="true">{_esc(details['icon'])}</div>
                <div><h3>{_esc(booking.service)}</h3><p class="sa-muted">{_esc(details['category'])}</p></div></div>
                <div class="sa-summary-row"><span>Booking ID</span><strong>{_esc(booking.booking_id)}</strong></div>
                <div class="sa-summary-row"><span>Customer Name</span><strong>{_esc(booking.customer_name)}</strong></div>
                <div class="sa-summary-row"><span>Mobile Number</span><strong>{_esc(booking.mobile_number)}</strong></div>
                <div class="sa-summary-row"><span>Service</span><strong>{_esc(booking.service)}</strong></div>
                <div class="sa-summary-row"><span>Quantity</span><strong>{booking.quantity}</strong></div>
                <div class="sa-summary-row"><span>Booking Date</span><strong>{_esc(booking.appointment_date)}</strong></div>
                <div class="sa-summary-row"><span>Preferred Time</span><strong>{_esc(booking.appointment_time)}</strong></div>
                <div class="sa-summary-row"><span>Area</span><strong>{_esc(booking.area)}</strong></div>
                <div class="sa-summary-row"><span>Address</span><strong>{_esc(booking.address)}</strong></div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with right:
        st.markdown(
            f"""
            <div class="sa-review-card">
                <h3>Estimated Price</h3>
                <div class="sa-summary-row"><span>Sample unit price</span><strong>{_esc(format_money(booking.unit_price))}</strong></div>
                <div class="sa-summary-row"><span>Quantity</span><strong>{booking.quantity}</strong></div>
                <div class="sa-summary-row"><span>Calculation</span><strong>{_esc(format_money(booking.unit_price))} × {booking.quantity}</strong></div>
                <div class="sa-summary-row sa-total"><span>Estimated total</span><strong>{_esc(format_money(booking.estimated_total))}</strong></div>
                <div class="sa-summary-row"><span>Reward points earned</span><strong>{booking.reward_points_earned}</strong></div>
                <p class="sa-muted" style="margin-top:1rem;font-size:.82rem;">Illustrative sample pricing; not an official Sahulat quotation. No real money or hidden fees.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    if booking.instructions:
        st.info(f"Additional instructions: {booking.instructions}")
    if st.button("Book another service", key="book_another_service"):
        _reset_booking()
        st.session_state.page = "Book Now"
        st.rerun()


def _reset_booking() -> None:
    st.session_state.booking_step = "form"
    st.session_state.review_data = None
    st.session_state.confirmed_booking = None
    st.session_state.review_token_processed = False


def render_booking_form(estimator: BookingCostEstimator) -> None:
    """Render complete form → validate → review → confirm-save workflow."""
    if "booking_step" not in st.session_state:
        st.session_state.booking_step = "form"
    if "review_data" not in st.session_state:
        st.session_state.review_data = None
    if "confirmed_booking" not in st.session_state:
        st.session_state.confirmed_booking = None
    if "processed_review_tokens" not in st.session_state:
        st.session_state.processed_review_tokens = set()

    st.markdown(
        """
        <div class="sa-section-heading">
            <h2>Book a service</h2>
            <p>Enter your details, review the price breakdown, then confirm. Synthetic data only.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if st.session_state.booking_step == "confirmed" and isinstance(
        st.session_state.confirmed_booking, Booking
    ):
        render_confirmation(st.session_state.confirmed_booking)
        return

    if st.session_state.booking_step == "review" and isinstance(
        st.session_state.review_data, dict
    ):
        _render_review(estimator)
        return

    _render_booking_input(estimator)


def _render_booking_input(estimator: BookingCostEstimator) -> None:
    service_options = list(estimator.service_prices.keys())
    if st.session_state.get("booking_service") not in service_options:
        st.session_state.booking_service = DEFAULT_SERVICE

    st.markdown("<div class='sa-section-heading'><h3>Customer information</h3></div>", unsafe_allow_html=True)
    name_column, mobile_column = st.columns(2, gap="medium")
    with name_column:
        customer_name = st.text_input(
            "Customer Full Name *",
            placeholder="Enter your full name",
            key="customer_name",
            help="Required. Use synthetic/fictional customer data.",
        )
    with mobile_column:
        mobile_number = st.text_input(
            "Mobile Number *",
            placeholder="03001234567 or +92 300 1234567",
            key="mobile_number",
            help="Valid Pakistani mobile number; synthetic data for testing.",
        )

    area_column, address_column = st.columns(2, gap="medium")
    with area_column:
        karachi_area = st.selectbox("Karachi Area *", KARACHI_AREAS, key="karachi_area")
        other_area = ""
        if karachi_area == "Other":
            other_area = st.text_input(
                "Enter your area *",
                placeholder="Your Karachi area",
                key="other_area",
                help="Enter your area manually when Other is selected.",
            )
    with address_column:
        address = st.text_area(
            "Complete House/Street Address *",
            placeholder="House/street + complete address in Karachi",
            key="address",
            height=95,
        )

    st.markdown("<div class='sa-section-heading'><h3>Booking details</h3></div>", unsafe_allow_html=True)
    service_column, quantity_column = st.columns([1.4, 0.6], gap="medium")
    with service_column:
        service = st.selectbox("Selected Service *", service_options, key="booking_service")
    with quantity_column:
        quantity_value = st.number_input(
            "Quantity *",
            min_value=1,
            value=1,
            step=1,
            key="booking_quantity",
            help="Positive whole number.",
        )

    date_column, time_column = st.columns(2, gap="medium")
    with date_column:
        appointment_date_value = st.date_input(
            "Booking Date *",
            value=date.today() + timedelta(days=1),
            min_value=date.today(),
            key="appointment_date",
            format="YYYY-MM-DD",
        )
    with time_column:
        appointment_time_value = st.time_input(
            "Preferred Time *",
            value=time(9, 0),
            key="appointment_time",
            step=1800,
        )

    instructions = st.text_area(
        "Additional Instructions (optional)",
        placeholder="Any synthetic details the service provider should know…",
        key="instructions",
        height=90,
        max_chars=1000,
    )

    details = service_details(service)
    unit_price = Decimal(str(estimator.service_prices[service]))
    try:
        validated_quantity = estimator.validate_quantity(quantity_value)
        estimated_total = estimator.calculate_total(service, validated_quantity)
    except ValidationError as exc:
        st.warning(str(exc))
        validated_quantity = 0
        estimated_total = Decimal("0.00")

    st.markdown(
        f"""
        <div class="sa-section-heading"><h3>Selected service details</h3></div>
        <div class="sa-review-card">
            <div class="sa-review-head"><div class="sa-icon" aria-hidden="true">{_esc(details['icon'])}</div>
                <div><h3>{_esc(service)}</h3><p class="sa-muted">{_esc(details['category'])}</p></div>
                <span class="sa-badge sa-badge-green" style="margin-left:auto;">Sample pricing</span>
            </div>
            <p class="sa-muted">{_esc(details['description'])}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    left, right = st.columns([1.25, 0.85], gap="medium")
    with left:
        st.markdown("<div class='sa-section-heading'><h3>Price breakdown</h3></div>", unsafe_allow_html=True)
        st.table(
            [
                {"Item": "Sample unit price", "Amount": format_money(unit_price)},
                {"Item": "Quantity", "Amount": str(validated_quantity or quantity_value)},
                {"Item": "Estimated total (PKR)", "Amount": format_money(estimated_total)},
            ]
        )
        reward_points = reward_points_for_amount(estimated_total) if validated_quantity else 0
        st.caption(f"Reward points for this confirmed booking: {reward_points}")
    with right:
        display_quantity = validated_quantity or quantity_value
        summary_area = other_area.strip() if karachi_area == "Other" else karachi_area
        st.markdown(
            f"""
            <div class="sa-booking-summary">
                <h3>Booking summary</h3>
                <div class="sa-summary-row"><span>Customer</span><strong>{_esc(customer_name.strip() or 'Not entered')}</strong></div>
                <div class="sa-summary-row"><span>Service</span><strong>{_esc(service)}</strong></div>
                <div class="sa-summary-row"><span>Quantity</span><strong>{_esc(display_quantity)}</strong></div>
                <div class="sa-summary-row"><span>Sample unit price</span><strong>{_esc(format_money(unit_price))}</strong></div>
                <div class="sa-summary-row sa-total"><span>Estimated total</span><strong>{_esc(format_money(estimated_total))}</strong></div>
                <div class="sa-summary-row"><span>Booking date</span><strong>{_esc(appointment_date_value)}</strong></div>
                <div class="sa-summary-row"><span>Preferred time</span><strong>{_esc(appointment_time_value.strftime('%H:%M'))}</strong></div>
                <div class="sa-summary-row"><span>Area</span><strong>{_esc(summary_area or 'Not selected')}</strong></div>
                <p class="sa-muted" style="font-size:.78rem;margin-top:.8rem;">Illustrative sample pricing · no invented fees</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    try:
        key = customer_identifier(mobile_number, customer_name)
        saved_bookings = estimator.repository.load()
        available_points = reward_points_balance(saved_bookings, key) if key else reward_points_balance(saved_bookings)
    except BookingStorageError:
        available_points = 0
    st.info(
        f"Available reward points: {available_points}. "
        "Demo rules: earn 1 point per PKR 100 of a confirmed booking; "
        "cancelling deducts 10% of points earned from that booking, rounded half-up "
        "to a whole point, capped so balance never goes negative. No real financial charge."
    )

    st.write("")
    if st.button("Review Booking", type="primary", key="review_booking", use_container_width=True):
        _handle_review(
            estimator,
            customer_name=customer_name,
            mobile_number=mobile_number,
            service=service,
            quantity=quantity_value,
            appointment_date=appointment_date_value,
            appointment_time=appointment_time_value,
            area=karachi_area,
            other_area=other_area,
            address=address,
            instructions=instructions,
        )


def _handle_review(
    estimator: BookingCostEstimator,
    customer_name: object,
    mobile_number: object,
    service: object,
    quantity: object,
    appointment_date: object,
    appointment_time: object,
    area: object,
    other_area: object = "",
    address: object = "",
    instructions: object = "",
) -> None:
    """Validate all required fields; enter review without saving."""
    try:
        validated_name = validate_customer_name(customer_name)
        validated_mobile = validate_mobile_number(mobile_number)
        validated_service = validate_service(service, estimator.service_prices)
        validated_quantity = validate_quantity(quantity)
        appointment_dt = parse_appointment(appointment_date, appointment_time, require_future=True)
        validated_area = validate_area(area, other_area)
        if address is None or not isinstance(address, str) or not address.strip():
            raise ValidationError("Complete address is required.")
        validated_address = address.strip()
        if len(validated_address) > 300:
            raise ValidationError("Complete address is too long.")
        if instructions is None:
            instructions = ""
        if not isinstance(instructions, str):
            raise ValidationError("Additional instructions must be text.")
        if len(instructions.strip()) > 1000:
            raise ValidationError("Additional instructions are too long.")
        total = estimator.calculate_total(validated_service, validated_quantity)
        unit_price = Decimal(str(estimator.service_prices[validated_service]))
    except ValidationError as exc:
        st.error(f"Please check your booking details. {exc}")
        return
    except (ValueError, TypeError):
        st.error("Invalid input. Please check your details. Booking was not saved.")
        return

    st.session_state.review_data = {
        "customer_name": validated_name,
        "mobile_number": validated_mobile,
        "service": validated_service,
        "quantity": validated_quantity,
        "appointment_date": appointment_dt.date().isoformat(),
        "appointment_time": appointment_dt.strftime("%H:%M"),
        "area": validated_area,
        "address": validated_address,
        "instructions": instructions.strip(),
        "unit_price": unit_price,
        "estimated_total": total,
        "reward_points_earned": reward_points_for_amount(total),
        "submission_token": uuid.uuid4().hex,
    }
    st.session_state.booking_step = "review"
    st.session_state.confirmed_booking = None
    st.rerun()


def _render_review(estimator: BookingCostEstimator) -> None:
    review = st.session_state.review_data
    assert isinstance(review, dict)
    service = str(review["service"])
    quantity = int(review["quantity"])
    unit_price = Decimal(str(review["unit_price"]))
    total = Decimal(str(review["estimated_total"]))
    details = service_details(service)

    st.markdown(
        f"""
        <div class="sa-review-card">
            <div class="sa-review-head"><div class="sa-icon" aria-hidden="true">{_esc(details['icon'])}</div>
                <div><h3>Review your booking</h3><p class="sa-muted">Check all details before final confirmation.</p></div>
                <span class="sa-badge sa-badge-green" style="margin-left:auto;">Not saved yet</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.write("")
    left, right = st.columns([1.15, 0.85], gap="medium")
    with left:
        st.markdown(
            f"""
            <div class="sa-review-card">
                <h3>Customer + booking details</h3>
                <div class="sa-summary-row"><span>Customer name</span><strong>{_esc(review['customer_name'])}</strong></div>
                <div class="sa-summary-row"><span>Mobile number</span><strong>{_esc(review['mobile_number'])}</strong></div>
                <div class="sa-summary-row"><span>Service</span><strong>{_esc(service)}</strong></div>
                <div class="sa-summary-row"><span>Category</span><strong>{_esc(details['category'])}</strong></div>
                <div class="sa-summary-row"><span>Quantity</span><strong>{quantity}</strong></div>
                <div class="sa-summary-row"><span>Booking date</span><strong>{_esc(review['appointment_date'])}</strong></div>
                <div class="sa-summary-row"><span>Preferred time</span><strong>{_esc(review['appointment_time'])}</strong></div>
                <div class="sa-summary-row"><span>Karachi area</span><strong>{_esc(review['area'])}</strong></div>
                <div class="sa-summary-row"><span>Complete address</span><strong>{_esc(review['address'])}</strong></div>
                <p class="sa-muted" style="margin-top:1rem;">{_esc(details['description'])}</p>
                {f"<p class='sa-muted'><strong>Additional instructions:</strong> {_esc(review['instructions'])}</p>" if review['instructions'] else ''}
            </div>
            """,
            unsafe_allow_html=True,
        )
    with right:
        st.markdown(
            f"""
            <div class="sa-booking-summary">
                <h3>Estimated cost + rewards</h3>
                <div class="sa-summary-row"><span>Sample unit price</span><strong>{_esc(format_money(unit_price))}</strong></div>
                <div class="sa-summary-row"><span>Quantity</span><strong>{quantity}</strong></div>
                <div class="sa-summary-row"><span>Calculation</span><strong>{_esc(format_money(unit_price))} × {quantity}</strong></div>
                <div class="sa-summary-row sa-total"><span>Estimated total</span><strong>{_esc(format_money(total))}</strong></div>
                <div class="sa-summary-row"><span>Reward points earned</span><strong>{review['reward_points_earned']}</strong></div>
                <p class="sa-muted" style="font-size:.78rem;margin-top:.8rem;">PKR · illustrative student-project sample price</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.write("")
    edit_column, confirm_column = st.columns(2, gap="medium")
    with edit_column:
        if st.button("Edit booking", key="edit_booking", use_container_width=True):
            st.session_state.booking_step = "form"
            st.rerun()
    with confirm_column:
        if st.button("Confirm Booking", type="primary", key="confirm_booking", use_container_width=True):
            _confirm_review(estimator, review)


def _confirm_review(estimator: BookingCostEstimator, review: dict) -> None:
    """Persist one reviewed booking once; only show success after actual save."""
    token = review.get("submission_token")
    if not isinstance(token, str) or not token:
        st.error("Invalid booking review. Please start again. Booking was not saved.")
        st.session_state.booking_step = "form"
        return

    processed_tokens = st.session_state.processed_review_tokens
    if token in processed_tokens:
        if isinstance(st.session_state.get("confirmed_booking"), Booking):
            st.session_state.booking_step = "confirmed"
            st.rerun()
        st.error("This booking review has already been processed. Booking was not saved again.")
        return

    try:
        booking = estimator.create_booking(
            customer_name=str(review["customer_name"]),
            mobile_number=str(review["mobile_number"]),
            service=str(review["service"]),
            quantity=int(review["quantity"]),
            appointment_date=str(review["appointment_date"]),
            appointment_time=str(review["appointment_time"]),
            area="Other" if str(review["area"]) not in KARACHI_AREAS else str(review["area"]),
            other_area=str(review["area"]) if str(review["area"]) not in KARACHI_AREAS else "",
            address=str(review["address"]),
            instructions=str(review["instructions"]),
        )
    except ValidationError as exc:
        st.error(f"Please check your booking details. {exc}")
        return
    except BookingStorageError as exc:
        st.error(f"Could not save your booking safely. Booking was not saved. {exc}")
        return
    except OSError as exc:
        st.error(f"Could not access booking file. Booking was not saved. {exc}")
        return
    except (ValueError, TypeError):
        st.error("Invalid input. Please check your details. Booking was not saved.")
        return
    except Exception:
        st.error("Something went wrong. Booking was not saved. Please try again.")
        return

    processed_tokens.add(token)
    st.session_state.confirmed_booking = booking
    st.session_state.booking_step = "confirmed"
    st.session_state.review_data = None
    st.rerun()


def render_booking_history(repository: BookingRepository) -> None:
    """Separate saved Confirmed/Cancelled history + working cancellation."""
    st.markdown(
        """
        <div class="sa-section-heading">
            <h2>My Bookings</h2>
            <p>Saved synthetic bookings loaded safely from CSV. Confirmed and Cancelled records are retained.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    try:
        bookings: List[Booking] = repository.load()
    except BookingStorageError as exc:
        st.error(f"Could not read saved bookings safely. No data was changed. {exc}")
        return
    except OSError as exc:
        st.error(f"Could not read booking file. No data was changed. {exc}")
        return
    except Exception:
        st.error("Could not read saved bookings. No data was changed.")
        return

    cancellation_notice = st.session_state.pop("cancellation_notice", None)
    if cancellation_notice:
        st.success(cancellation_notice)

    if not bookings:
        st.markdown(
            """
            <div class="sa-empty">
                <div class="sa-icon" aria-hidden="true">▣</div>
                <h3>No bookings yet</h3>
                <p>Confirmed and cancelled synthetic bookings will appear here. Missing or empty CSV files are safe.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Book your first service", key="book_first_service", type="primary"):
            st.session_state.page = "Book Now"
            _reset_booking()
            st.rerun()
        return

    total_points = reward_points_balance(bookings)
    confirmed_count = sum(1 for booking in bookings if booking.is_active())
    cancelled_count = sum(1 for booking in bookings if booking.is_cancelled())
    summary_columns = st.columns(4, gap="medium")
    summary_columns[0].metric("Saved bookings", len(bookings))
    summary_columns[1].metric("Confirmed", confirmed_count)
    summary_columns[2].metric("Cancelled", cancelled_count)
    summary_columns[3].metric("Available reward points", total_points)
    st.info(
        "Demo reward points only; no real money or hidden cancellation fee. "
        "Earn 1 point per PKR 100 of a confirmed booking. On cancellation, deduct "
        "10% of points earned from that booking, rounded half-up to a whole point; "
        "points cannot go negative and cannot be deducted twice."
    )

    for booking in bookings:
        details = service_details(booking.service)
        is_cancelled = booking.is_cancelled()
        badge_class = "" if is_cancelled else "sa-badge-green"
        status_label = booking.status
        customer_key = customer_identifier(booking.mobile_number, booking.customer_name)
        points_to_deduct = 0
        if not is_cancelled:
            points_to_deduct = min(
                cancellation_points_deduction(booking.reward_points_earned),
                reward_points_balance(bookings, customer_key),
            )
        booking_date = booking.appointment_date or booking.created_at[:10] or "Not recorded"
        booking_time = booking.appointment_time or "Not recorded"
        mobile_display = booking.mobile_number or "Not recorded"
        address_display = booking.address or "Not recorded"
        area_display = booking.area or "Not recorded"
        cancelled_display = booking.cancelled_at or "—"

        st.markdown(
            f"""
            <div class="sa-booking-card">
                <div style="flex:1;">
                    <span class="sa-badge {badge_class}">{_esc(status_label)}</span>
                    <h3>{_esc(details['icon'])} {_esc(booking.service)}</h3>
                    <p><strong>Booking ID:</strong> {_esc(booking.booking_id)} · {_esc(booking.created_at)}</p>
                    <p><strong>Customer:</strong> {_esc(booking.customer_name)} · <strong>Mobile:</strong> {_esc(mobile_display)}</p>
                    <p><strong>Address:</strong> {_esc(address_display)}</p>
                    <p><strong>Area:</strong> {_esc(area_display)} · <strong>Quantity:</strong> {booking.quantity}</p>
                    <p><strong>Booking date:</strong> {_esc(booking_date)} · <strong>Preferred time:</strong> {_esc(booking_time)}</p>
                    <p><strong>Reward points earned:</strong> {booking.reward_points_earned} · <strong>Points deducted:</strong> {booking.reward_points_deducted}</p>
                    <p><strong>Cancelled at:</strong> {_esc(cancelled_display)}</p>
                    {f"<p class='sa-muted'>{_esc(booking.instructions)}</p>" if booking.instructions else ''}
                </div>
                <div class="sa-booking-amount">{_esc(format_money(booking.estimated_total))}<small style="display:block;font-size:.72rem;font-weight:500;">Estimated total</small></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if is_cancelled:
            st.caption("This booking is Cancelled and retained in history. It cannot be cancelled again or lose points twice.")
            continue

        st.markdown("**Cancel this booking?**")
        st.warning(
            f"Cancellation confirmation: changing this booking to Cancelled will deduct "
            f"**{points_to_deduct} reward point(s)** from this customer. "
            f"Rule: 10% of {booking.reward_points_earned} point(s) earned from this booking, "
            "rounded half-up to a whole point; capped at zero balance. No real money is charged."
        )
        confirm_key = f"confirm_cancel_{booking.booking_id}"
        cancel_key = f"cancel_btn_{booking.booking_id}"
        confirm_cancellation = st.checkbox(
            "I confirm I want to cancel this booking and accept the points deduction",
            key=confirm_key,
        )
        if st.button("Cancel Booking", key=cancel_key, use_container_width=True):
            if not confirm_cancellation:
                st.error("Please tick the confirmation box first. No booking was cancelled and no points were deducted.")
            else:
                try:
                    cancelled = repository.cancel_booking(booking.booking_id)
                except ValidationError as exc:
                    st.error(str(exc))
                except BookingStorageError as exc:
                    st.error(f"Could not save cancellation safely. No changes were made. {exc}")
                except OSError as exc:
                    st.error(f"Could not access booking file. No changes were made. {exc}")
                except Exception:
                    st.error("Could not cancel booking. No changes were made.")
                else:
                    st.session_state.cancellation_notice = (
                        f"Booking {cancelled.booking_id} cancelled. "
                        f"Reward points deducted: {cancelled.reward_points_deducted}. "
                        "Cancelled record retained in My Bookings."
                    )
                    st.rerun()
        st.divider()


def render_my_bookings(repository: BookingRepository) -> None:
    render_booking_history(repository)


def render_about() -> None:
    st.markdown(
        """
        <div class="sa-section-heading">
            <h2>About Sahulat</h2>
            <p>Sahulat – Your Services, Made Simple.</p>
        </div>
        <div class="sa-review-card">
            <p>
                Sahulat is a professional student-project service-booking marketplace demonstration.
                Customers can discover clearly labelled sample services, complete a booking, see an automatic
                PKR estimate + reward summary, review details, confirm, view saved Confirmed/Cancelled history,
                and cancel eligible Confirmed bookings.
            </p>
            <p class="sa-muted">
                Prices are illustrative project assumptions, not official Sahulat prices. Reward points are demo
                project rules, not real financial charges. No real provider availability, customer data, payment,
                external cancellation fee, or invented official policy is claimed.
            </p>
            <h3>Simple booking flow</h3>
            <p>Choose service → Enter details → Review estimate → Confirm saved booking → View/cancel in My Bookings.</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_footer() -> None:
    st.markdown(
        """
        <footer class="sa-footer">
            <div class="sa-footer-grid">
                <div><h4>Sahulat</h4><p>Your Services, Made Simple.</p><p>Original student-project marketplace demonstration.</p></div>
                <div><h4>Explore</h4><p>Home</p><p>Services</p><p>Book Now</p><p>My Bookings</p><p>About</p></div>
                <div><h4>Transparency</h4><p>Sample prices only</p><p>Synthetic data only</p><p>Safe CSV booking records</p></div>
            </div>
            <div class="sa-footer-bottom">Sahulat · Student project · No invented official pricing or policies</div>
        </footer>
        """,
        unsafe_allow_html=True,
    )


def main() -> None:
    """Run the Sahulat Streamlit marketplace."""
    st.set_page_config(
        page_title="Sahulat – Your Services, Made Simple",
        page_icon="🟢",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.markdown(CSS, unsafe_allow_html=True)

    if "page" not in st.session_state:
        st.session_state.page = "Home"
    if st.session_state.page not in PAGES:
        st.session_state.page = "Home"

    with st.sidebar:
        render_brand()
        current_page = st.session_state.page
        choice = st.radio(
            "Navigation",
            PAGES,
            index=PAGES.index(current_page),
            label_visibility="collapsed",
        )
        st.session_state.page = choice
        st.divider()
        st.markdown(
            "<div class='sa-sidebar-note'><strong>Student project</strong><br/>All prices and booking data are synthetic samples. Nothing is committed to an official Sahulat policy.</div>",
            unsafe_allow_html=True,
        )

    repository = BookingRepository(CSV_PATH)
    estimator = BookingCostEstimator(repository, SERVICE_PRICES)

    page = st.session_state.page
    if page == "Home":
        render_home()
    elif page == "Services":
        render_services()
    elif page == "Book Now":
        render_booking_form(estimator)
    elif page == "My Bookings":
        render_my_bookings(repository)
    elif page == "About":
        render_about()
    else:
        render_home()

    render_footer()


if __name__ == "__main__":
    main()
