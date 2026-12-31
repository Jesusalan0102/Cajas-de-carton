"""Estructura común de las pantallas: estilos, menú lateral y sesión."""
import json

from cajas.roles import ROLES

BASE_STYLE = """
<link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/@tabler/icons-webfont@3.11.0/tabler-icons.min.css">
<style>
    :root {
        --brand-blue: #002B5B;
        --brand-accent: #0057A8;
        --brand-light: #E8F0FB;
        --brand-success: #16a34a;
        --brand-warn: #d97706;
        --brand-danger: #dc2626;
        --bg-page: #EEF2F9;
        --bg-page-2: #F5F7FB;
        --bg-page-3: #EAF0FB;
        --bg-surface: #ffffff;
        --bg-surface-2: #f8fafc;
        --text-primary: #1f2937;
        --text-secondary: #6b7280;
        --border-color: #e5e7eb;
        --border-color-soft: #f0f0f0;
        --shadow-soft: rgba(0,43,91,0.08);
    }
    body.theme-dark {
        --bg-page: #0b1220;
        --bg-page-2: #0e1626;
        --bg-page-3: #0c1424;
        --bg-surface: #141d2e;
        --bg-surface-2: #182338;
        --text-primary: #e5e9f0;
        --text-secondary: #9aa6b8;
        --border-color: #283854;
        --border-color-soft: #1f2c42;
        --shadow-soft: rgba(0,0,0,0.4);
        --brand-light: #1a2b45;
    }
    * { box-sizing: border-box; font-family: 'Inter', system-ui, -apple-system, sans-serif; }
    body {
        -webkit-font-smoothing: antialiased; -moz-osx-font-smoothing: grayscale;
        text-rendering: optimizeLegibility;
        line-height: 1.5;
        background: linear-gradient(135deg, var(--bg-page) 0%, var(--bg-page-2) 60%, var(--bg-page-3) 100%);
        margin: 0; padding: 0; transition: background 0.25s ease;
    }
    .sidebar {
        background: linear-gradient(180deg, var(--brand-blue) 0%, #01418a 60%, #0056b3 100%);
        color: white; width: 21rem; height: 100vh; position: fixed;
        top: 0; left: 0; padding: 1.5rem 1rem; box-shadow: 4px 0 20px rgba(0,0,0,0.1);
        z-index: 100; overflow-y: auto; display: flex; flex-direction: column;
    }
    body.theme-dark .sidebar {
        background: linear-gradient(180deg, #060d1a 0%, #0a1830 60%, #0c2040 100%);
    }
    .main-content { margin-left: 21rem; padding: 2rem; padding-left: calc(2rem + 58px); min-height: 100vh; transition: margin-left 0.3s ease, padding-left 0.3s ease; }
    body.sidebar-hidden .main-content { padding-left: 2rem; }
    .main-header {
        font-size: 1.75rem; font-weight: 700; letter-spacing: -0.02em; color: var(--brand-blue);
        border-bottom: 3px solid var(--brand-accent); padding-bottom: 12px; margin-bottom: 24px;
        display: flex; align-items: center; gap: 12px;
    }
    body.theme-dark .main-header { color: #cfe0ff; }
    .section-title {
        font-size: 0.92rem; font-weight: 700; color: var(--brand-blue);
        border-left: 4px solid var(--brand-accent); padding: 9px 14px;
        margin: 22px 0 14px 0; background: var(--bg-surface); border-radius: 0 8px 8px 0;
        box-shadow: 0 2px 8px var(--shadow-soft);
    }
    body.theme-dark .section-title { color: #cfe0ff; }
    .time-badge {
        background: var(--brand-blue); color: white; padding: 6px 16px;
        border-radius: 24px; font-size: 0.82rem; font-weight: 600;
        box-shadow: 0 2px 8px rgba(0,43,91,0.25); display: inline-block;
    }
    .kpi-wrap { background: var(--bg-surface); border-radius: 16px; padding: 20px 22px 18px; text-align: center; box-shadow: 0 4px 20px var(--shadow-soft); border-top: 5px solid var(--brand-accent); transition: transform 0.2s, background 0.25s; position: relative; overflow: hidden; }
    .kpi-wrap::after { content: ''; position: absolute; top: 0; right: 0; width: 60px; height: 60px; background: rgba(0,87,168,0.04); border-radius: 0 0 0 60px; }
    .kpi-wrap:hover { transform: translateY(-3px); box-shadow: 0 8px 28px var(--shadow-soft); }
    .kpi-wrap.green  { border-top-color: var(--brand-success); }
    .kpi-wrap.amber  { border-top-color: var(--brand-warn); }
    .kpi-wrap.red    { border-top-color: var(--brand-danger); }
    .kpi-wrap.purple { border-top-color: #7c3aed; }
    .kpi-num { font-size: 2.4rem; font-weight: 800; line-height: 1.1; color: var(--text-primary); }
    .kpi-wrap.green  .kpi-num { color: var(--brand-success); }
    .kpi-wrap.amber  .kpi-num { color: var(--brand-warn); }
    .kpi-wrap.red    .kpi-num { color: var(--brand-danger); }
    .kpi-wrap.purple .kpi-num { color: #7c3aed; }
    .kpi-lbl { font-size: 0.73rem; color: var(--text-secondary); font-weight: 600; text-transform: uppercase; letter-spacing: 0.6px; margin-top: 6px; }
    .nav-item { display: flex; align-items: center; gap: 10px; padding: 10px 16px; border-radius: 8px; color: #e0eaff; font-weight: 500; margin-bottom: 4px; text-decoration: none; transition: background 0.2s; }
    .nav-item i { font-size: 18px; flex-shrink: 0; }
    .nav-item:hover, .nav-item.active { background: rgba(255,255,255,0.15); color: white; }
    .btn-primary { background: linear-gradient(135deg, var(--brand-blue) 0%, var(--brand-accent) 100%); color: white; border: none; border-radius: 10px; padding: 14px 20px; font-weight: 600; font-size: 1rem; cursor: pointer; transition: transform 0.2s, box-shadow 0.2s; width: 100%; text-align: center; }
    .btn-primary:hover { transform: translateY(-2px); box-shadow: 0 6px 16px rgba(0,43,91,0.3); }
    .btn-danger { background: var(--brand-danger); color: white; border: none; border-radius: 10px; padding: 14px 20px; font-weight: 600; font-size: 1rem; cursor: pointer; width: 100%; text-align: center; }
    .btn-success { background: var(--brand-success); color: white; border: none; border-radius: 10px; padding: 14px 20px; font-weight: 600; font-size: 1rem; cursor: pointer; width: 100%; text-align: center; }
    .btn-warning { background: var(--brand-warn); color: white; border: none; border-radius: 10px; padding: 14px 20px; font-weight: 600; font-size: 1rem; cursor: pointer; width: 100%; text-align: center; }
    input, textarea, select { border: 1px solid var(--border-color); border-radius: 10px; padding: 12px; font-size: 16px; transition: border-color 0.2s; width: 100%; margin-bottom: 12px; background: var(--bg-surface); color: var(--text-primary); }
    input:focus, textarea:focus, select:focus { outline: none; border-color: var(--brand-accent); box-shadow: 0 0 0 3px rgba(0,87,168,0.1); }
    table { width: 100%; border-collapse: collapse; background: var(--bg-surface); border-radius: 12px; overflow: hidden; box-shadow: 0 4px 12px var(--shadow-soft); }
    th { background: var(--bg-surface-2); padding: 12px; text-align: left; font-weight: 600; color: var(--brand-blue); border-bottom: 2px solid var(--border-color); }
    body.theme-dark th { color: #cfe0ff; }
    td { padding: 12px; border-bottom: 1px solid var(--border-color-soft); color: var(--text-primary); }
    .badge { display: inline-block; padding: 4px 12px; border-radius: 20px; font-size: 0.75rem; font-weight: 600; }
    .bloqueo-card { background: #fef2f2; border: 1.5px solid #fca5a5; border-left: 5px solid var(--brand-danger); border-radius: 10px; padding: 14px 18px; margin: 8px 0; }
    .evidencia-info { background: #eff6ff; border: 1px solid #bfdbfe; border-left: 5px solid #3b82f6; border-radius: 10px; padding: 12px 18px; margin-bottom: 14px; }
    .inv-info-bar { background: linear-gradient(90deg, var(--brand-blue) 0%, var(--brand-accent) 100%); color: white; padding: 14px 20px; border-radius: 12px; font-weight: 600; margin-bottom: 16px; display: flex; align-items: center; gap: 10px; }
    .tv-field-badge { background: var(--brand-light); border: 1px solid #c3d4f0; border-radius: 8px; padding: 6px 12px; font-size: 0.82rem; color: var(--brand-blue); font-weight: 600; display: inline-block; margin-bottom: 8px; }
    body.theme-dark .tv-field-badge { color: #cfe0ff; border-color: #2c4570; }
    /* Visor: ocultar botones de acción */
    body.visor-mode .btn-primary,
    body.visor-mode .btn-danger,
    body.visor-mode .btn-success,
    body.visor-mode .btn-warning,
    body.visor-mode button:not(.logout-btn):not(.hamburger):not(.theme-toggle) { display: none !important; }
    body.visor-mode input, body.visor-mode select, body.visor-mode textarea { pointer-events: none; background: var(--bg-surface-2); }
    body.visor-mode .admin-only { display: none !important; }
    .visor-banner { background: #fef3c7; border: 1px solid #f59e0b; color: #92400e; padding: 8px 16px; border-radius: 8px; font-size: 0.82rem; font-weight: 600; text-align: center; margin-bottom: 16px; }
    .login-card { background: white; padding: 36px 40px; border-radius: 20px; box-shadow: 0 12px 40px rgba(0,43,91,0.18); border: 1px solid #e2e8f2; }
    .user-chip { background: rgba(255,255,255,0.12); border: 1px solid rgba(255,255,255,0.22); border-radius: 50px; padding: 6px 14px; color: white; font-size: 0.82rem; font-weight: 500; display: inline-block; margin-top: 4px; }
    .logout-btn { background: rgba(220,38,38,0.25); border: 1px solid rgba(220,38,38,0.5); padding: 14px 20px; border-radius: 10px; color: white; font-weight: 600; font-size: 1rem; cursor: pointer; display: flex; align-items: center; justify-content: center; gap: 8px; width: 100%; transition: background 0.2s; flex-shrink: 0; }
    .logout-btn:hover { background: rgba(220,38,38,0.45); }
    .modal { position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.5); display: none; justify-content: center; align-items: center; z-index: 200; }
    .modal-content { background: var(--bg-surface); color: var(--text-primary); padding: 24px; border-radius: 16px; width: 90%; max-width: 500px; max-height: 80vh; overflow-y: auto; box-shadow: 0 12px 40px rgba(0,0,0,0.2); }
    .modal-content input { margin-bottom: 10px; }
    .modal-content .btn-primary, .modal-content .btn-danger, .modal-content .btn-success { margin-top: 8px; }
    .hamburger {
        display: flex; position: fixed; top: 14px; left: 14px; z-index: 300;
        background: var(--brand-blue); color: white; border: none; border-radius: 10px;
        width: 44px; height: 44px; font-size: 1.3rem; cursor: pointer;
        box-shadow: 0 4px 12px rgba(0,43,91,0.35); align-items: center; justify-content: center;
        transition: left 0.3s ease;
    }
    .hamburger.sidebar-open { left: calc(21rem + 14px); }
    .overlay { display: none; position: fixed; top: 0; left: 0; width: 100%; height: 100%; background: rgba(0,0,0,0.45); z-index: 99; }
    .sidebar { transition: transform 0.3s ease; }
    body.sidebar-hidden .sidebar { transform: translateX(-100%); }
    body.sidebar-hidden .main-content { margin-left: 0; padding-top: 4rem; }
    body.sidebar-hidden .hamburger { left: 14px; }

    /* ── Toggle de tema (sol/luna) ─────────────────────────────────────── */
    .theme-toggle {
        background: rgba(255,255,255,0.12); border: 1px solid rgba(255,255,255,0.22);
        color: white; border-radius: 10px; padding: 10px 14px; font-size: 0.85rem;
        font-weight: 600; cursor: pointer; width: 100%; display: flex; align-items: center;
        justify-content: center; gap: 8px; margin-bottom: 10px; transition: background 0.2s;
    }
    .theme-toggle:hover { background: rgba(255,255,255,0.2); }

    @media (max-width: 900px) {
        .main-header { font-size: 1.2rem; }
        .kpi-num { font-size: 1.6rem; }
        .sidebar { width: 80vw; max-width: 300px; transform: translateX(-100%); }
        .sidebar.open { transform: translateX(0); }
        .main-content { margin-left: 0; padding: 1rem; padding-top: 4rem; }
        .overlay.open { display: block; }
        .hamburger { left: 14px !important; }
        body.sidebar-hidden .main-content { padding-top: 4rem; }
    }

    /* ── Búsqueda global (Ctrl+K) ────────────────────────────────────── */
    .global-search-trigger {
        display: flex; align-items: center; gap: 8px;
        background: var(--card-bg, #fff); border: 1px solid var(--border-color, #d8dee6);
        border-radius: 8px; padding: 8px 14px; font-size: 0.85rem; cursor: pointer;
        color: var(--text-secondary, #5a6b82);
    }
    .global-search-trigger:hover { border-color: #6366f1; color: #6366f1; }
    .global-search-trigger-kbd {
        font-size: 0.7rem; background: rgba(99,102,241,0.1); color: #6366f1;
        padding: 2px 6px; border-radius: 4px; font-family: monospace;
    }
    @media (max-width: 640px) { .global-search-trigger-label, .global-search-trigger-kbd { display: none; } }

    .global-search-overlay {
        display: none; position: fixed; inset: 0; background: rgba(15,23,42,0.55);
        z-index: 3000; align-items: flex-start; justify-content: center; padding-top: 10vh;
    }
    .global-search-overlay.open { display: flex; }
    .global-search-box {
        width: min(560px, 92vw); background: var(--card-bg, #fff); border-radius: 14px;
        box-shadow: 0 20px 60px rgba(0,0,0,0.35); overflow: hidden; max-height: 70vh;
        display: flex; flex-direction: column;
    }
    .global-search-box input {
        border: none; border-bottom: 1px solid var(--border-color, #e5e9f0); padding: 18px 20px;
        font-size: 1.05rem; outline: none; background: transparent; color: var(--text-primary, #1a2332);
    }
    .global-search-results { overflow-y: auto; padding: 8px 0; }
    .global-search-hint { padding: 16px 20px; color: var(--text-secondary, #8a97ab); font-size: 0.9rem; margin: 0; }
    .global-search-section {
        padding: 10px 20px 4px; font-size: 0.72rem; font-weight: 700; letter-spacing: .04em;
        text-transform: uppercase; color: #6366f1;
    }
    .global-search-item {
        display: flex; flex-direction: column; padding: 10px 20px; text-decoration: none;
        color: var(--text-primary, #1a2332); border-bottom: 1px solid var(--border-color, #f0f2f5);
    }
    .global-search-item:hover { background: rgba(99,102,241,0.08); }
    .global-search-item-titulo { font-weight: 600; font-size: 0.92rem; }

    /* ══════════════════════════════════════════════════════════════════
       TEMA JASS TRACE v2 — apariencia del tablero "Indicadores por Técnico"
       (colores muestreados de la imagen de referencia)
       ══════════════════════════════════════════════════════════════════ */
    :root {
        --brand-blue: #062F67;         /* encabezado, barras de panel, cabeceras de tabla */
        --brand-accent: #1655A2;       /* elemento activo del menú */
        --brand-light: #E7F1FE;        /* cajas de nota / fondos suaves */
        --bg-page: #F3F7FC; --bg-page-2: #F5F9FE; --bg-page-3: #F1F6FC;
        --bg-surface-2: #F8FBFF;
        --border-color: #D5E4F8; --border-color-soft: #E6EEF8;
        --shadow-soft: rgba(6,47,103,0.07);
        --sidebar-bg: #04295E;
        --sidebar-w: 17rem;
    }
    body { background: var(--bg-page-2); }

    /* Sidebar: azul marino plano con brillo azul en la esquina inferior */
    .sidebar { background: linear-gradient(200deg, #04295E 58%, #07439D 100%); padding: 1.1rem 1rem; box-shadow: none; }
    body.theme-dark .sidebar { background: linear-gradient(200deg, #060d1a 58%, #0a2552 100%); }
    .brand-chip { display: inline-block; background: transparent; padding: 0; }
    .brand-chip img { width: 92px; height: 92px; border-radius: 50%; display: block; }
    .side-tag { text-align: center; color: #C9DBF5; font-size: .8rem; margin: 12px 0 0; }
    .nav-item { border-radius: 0; margin: 0 -1rem 2px; padding: 13px 1.35rem; color: #fff; font-weight: 500; font-size: .98rem; gap: 14px; }
    .nav-item i { font-size: 21px; }
    .nav-item:hover { background: rgba(255,255,255,0.10); }
    .nav-item.active { background: #1655A2; }
    body.theme-dark .nav-item.active { background: #17407c; }
    .user-chip { background: rgba(255,255,255,0.10); }

    /* Encabezado azul con título, subtítulo y bloque de total */
    .app-header {
        background: #062F67; color: #fff; display: flex; align-items: center; justify-content: space-between;
        gap: 16px; flex-wrap: wrap; min-height: 5.4rem; padding: 1rem 1.75rem 1rem calc(1.75rem + 54px);
    }
    body.theme-dark .app-header { background: #0a1830; }
    .app-header h1 { margin: 0; font-size: 1.9rem; font-weight: 700; letter-spacing: -0.02em; line-height: 1.15; color: #fff; }
    .app-header-sub { font-size: 1.05rem; color: #D6E4F7; margin-top: 2px; font-weight: 400; }
    .app-header-r { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
    .app-header .time-badge { background: rgba(255,255,255,0.12); border: 1px solid rgba(255,255,255,0.25); box-shadow: none; }
    .app-header .global-search-trigger { background: rgba(255,255,255,0.10); border-color: rgba(255,255,255,0.28); color: #fff; }
    .app-header .global-search-trigger:hover { border-color: #fff; color: #fff; }
    .app-header .global-search-trigger-kbd { background: rgba(255,255,255,0.18); color: #fff; }
    .app-header-total { display: flex; align-items: center; gap: 14px; padding-left: 22px; margin-left: 6px; border-left: 1px solid rgba(255,255,255,0.28); }
    .app-header-total > i { font-size: 44px; }
    .app-header-total span { display: block; font-size: .98rem; color: #D6E4F7; }
    .app-header-total b { display: block; font-size: 2.2rem; font-weight: 700; line-height: 1.05; }
    .app-body { padding: 1.25rem 1.75rem 2rem; }
    .main-content, body.sidebar-hidden .main-content { padding: 0 !important; }
    .hamburger { top: 18px; background: rgba(255,255,255,0.14); border: 1px solid rgba(255,255,255,0.30); box-shadow: none; }
    .hamburger:hover { background: rgba(255,255,255,0.24); }
    .hamburger:focus-visible, .nav-item:focus-visible, .rm-btn:focus-visible { outline: 3px solid #7fb2ff; outline-offset: 2px; }

    @media (min-width: 901px) {
        .sidebar { width: var(--sidebar-w); }
        .main-content { margin-left: var(--sidebar-w); }
        .hamburger.sidebar-open { left: calc(var(--sidebar-w) + 14px); }
    }
    @media (max-width: 900px) {
        .app-header h1 { font-size: 1.3rem; }
        .app-header { padding: .8rem 1rem .8rem 4.2rem; min-height: 4.4rem; }
        .app-header-total > i { display: none; }
        .app-header-total b { font-size: 1.6rem; }
        .app-body { padding: 1rem; }
    }

    /* Tarjetas KPI, títulos de sección y tablas */
    .kpi-wrap { background: var(--bg-surface-2); border: 1px solid var(--border-color); border-top: 1px solid var(--border-color);
                border-radius: 10px; box-shadow: 0 1px 3px var(--shadow-soft); }
    .kpi-wrap::after { display: none; }
    .kpi-wrap:hover { transform: none; box-shadow: 0 2px 8px var(--shadow-soft); }
    .kpi-wrap.green  { border-top: 3px solid var(--brand-success); }
    .kpi-wrap.amber  { border-top: 3px solid var(--brand-warn); }
    .kpi-wrap.red    { border-top: 3px solid var(--brand-danger); }
    .kpi-wrap.purple { border-top: 3px solid #7c3aed; }
    .kpi-num { color: var(--brand-blue); font-weight: 700; letter-spacing: -0.02em; }
    body.theme-dark .kpi-num { color: #cfe0ff; }
    .kpi-lbl { text-transform: none; letter-spacing: 0; font-size: .82rem; font-weight: 600; color: var(--text-primary); }
    .section-title { background: var(--brand-blue); color: #fff; border-left: none; border-radius: 8px; padding: 9px 16px; font-size: .95rem; box-shadow: none; }
    body.theme-dark .section-title { background: #12305f; color: #fff; }
    table { border: 1px solid var(--border-color); border-radius: 10px; box-shadow: none; }
    th { background: var(--brand-blue); color: #fff; border-bottom: none; font-weight: 700; }
    body.theme-dark th { background: #12305f; color: #fff; }
    tbody tr:nth-child(even) td { background: #F4F7FD; }
    body.theme-dark tbody tr:nth-child(even) td { background: var(--bg-surface-2); }
    td { border-bottom: 1px solid var(--border-color-soft); }
    .login-card { border-radius: 14px; }
    .global-search-item-sub { font-size: 0.8rem; color: var(--text-secondary, #8a97ab); }
</style>
<style>
/* Tema JASS neón */
body.theme-dark{--bg-page:#060b16;--bg-page-2:#081020;--bg-page-3:#0a1428;--bg-surface:#0f1a2e;--bg-surface-2:#132240;--text-primary:#e8f1ff;--text-secondary:#9db0cc;--border-color:#21375c;--border-color-soft:#172844}
.app-header{border-bottom:1px solid #22d3ee66;box-shadow:0 8px 28px #0ea5e91f}
.section-title{background:var(--bg-surface);color:var(--text-primary);border:1px solid var(--border-color);border-left:4px solid #22d3ee;border-radius:8px}
body.theme-dark .section-title{color:var(--text-primary)}
.kpi-wrap,.tarjeta{background:var(--bg-surface);border:1px solid var(--border-color);border-radius:14px;transition:border-color .15s,box-shadow .15s}
.kpi-wrap:hover,.tarjeta:hover{border-color:#22d3ee;box-shadow:0 0 0 1px #22d3ee55,0 10px 30px #0891b226}
.nav-item{transition:background .15s,box-shadow .15s}
.nav-item.active{box-shadow:inset 3px 0 0 #22d3ee}
.nav-grupo summary{cursor:pointer;list-style:none}.nav-grupo summary::-webkit-details-marker{display:none}
.nav-grupo .flecha{margin-left:auto;transition:transform .15s}.nav-grupo[open] .flecha{transform:rotate(180deg)}
.sidebar details .nav-item:not(summary){padding-left:3rem;font-size:.92rem}
.sidebar .nav-item[data-id]{margin-left:-1rem}
.sidebar details .nav-item i{font-size:18px}
body.theme-dark .kpi-num,body.theme-dark .app-body h2,body.theme-dark .app-body h3,body.theme-dark .app-body h4,body.theme-dark .app-body a{color:var(--text-primary)}
body.theme-dark .kpi-wrap.green .kpi-num{color:#4ade80}body.theme-dark .kpi-wrap.amber .kpi-num{color:#fbbf24}body.theme-dark .kpi-wrap.red .kpi-num{color:#f87171}
body.theme-dark .app-body td,body.theme-dark .modal-content,body.theme-dark .modal-content label{color:var(--text-primary)}
body:not(.theme-dark) .form input,body:not(.theme-dark) .form select,body:not(.theme-dark) .form textarea{background:#fff;color:#14213d}
.tabla table{border-collapse:collapse;width:100%}
.tabla th{position:sticky;top:0;background:var(--bg-surface-2);color:var(--text-primary);text-align:left}
.tabla tbody tr:hover{background:#22d3ee14}
.tabla td{border-bottom:1px solid var(--border-color-soft)}
.modal-content{width:min(760px,94vw);max-width:94vw;border:1px solid var(--border-color);border-radius:16px}
.form input,.form select,.form textarea{background:var(--bg-surface-2);color:var(--text-primary);border:1px solid var(--border-color);border-radius:9px}
:focus-visible{outline:2px solid #22d3ee;outline-offset:2px}
@media (prefers-reduced-motion:reduce){*{transition:none!important}}
</style>
"""

_OFICINA = [r for r in ROLES if r != "tecnico"]

# (clave, icono Tabler, texto, url, roles que lo ven)
MENU = [
    ("tablero", "chart-bar", "Tablero", "/app/planta#tablero", _OFICINA),
    ("piso", "player-play", "Mis operaciones", "/app/planta#piso", ["tecnico", "lider", "admin"]),
    ("tareas", "checklist", "Tareas y evidencias", "/app/planta#tareas", ["admin", "lider", "calidad", "planeacion", "tecnico"]),
    ("documentos", "printer", "Documentos y QR", "/app/planta#documentos", ["admin", "lider", "calidad", "planeacion", "ventas"]),
    ("cotizaciones", "calculator", "Cotizaciones", "/app/planta#cotizaciones", ["admin", "ventas", "visor"]),
    ("pedidos", "shopping-cart", "Pedidos", "/app/planta#pedidos", ["admin", "ventas", "visor", "planeacion", "almacen", "lider"]),
    ("productos", "box", "Fichas técnicas", "/app/planta#productos", _OFICINA),
    ("herramentales", "cut", "Troqueles y grabados", "/app/planta#herramentales", ["admin", "diseno", "lider", "visor"]),
    ("ordenes", "clipboard-list", "Órdenes de producción", "/app/planta#ordenes", _OFICINA),
    ("planeacion", "calendar", "Planeación", "/app/planta#planeacion", ["admin", "planeacion", "lider", "visor"]),
    ("paros", "player-pause", "Paros", "/app/planta#paros", ["admin", "planeacion", "lider", "visor"]),
    ("calidad", "certificate", "Calidad", "/app/planta#calidad", ["admin", "calidad", "lider", "visor"]),
    ("compras", "truck-loading", "Compras", "/app/planta#compras", ["admin", "almacen", "visor"]),
    ("inventario", "stack-2", "Almacén", "/app/planta#inventario", ["admin", "almacen", "planeacion", "visor"]),
    ("embarques", "truck-delivery", "Embarques", "/app/planta#embarques", ["admin", "almacen", "ventas", "visor"]),
    ("mantenimiento", "tool", "Mantenimiento", "/app/planta#mantenimiento", ["admin", "lider", "planeacion", "visor", "tecnico"]),
    ("trazabilidad", "route", "Trazabilidad", "/app/planta#trazabilidad", _OFICINA),
    ("clientes", "users", "Clientes", "/app/planta#clientes", ["admin", "ventas", "visor"]),
    ("proveedores", "building-factory", "Proveedores", "/app/planta#proveedores", ["admin", "almacen", "visor"]),
    ("materiales", "package", "Materiales", "/app/planta#materiales", ["admin", "almacen", "diseno", "visor"]),
    ("maquinas", "settings", "Máquinas", "/app/planta#maquinas", ["admin", "planeacion", "lider", "visor"]),
    ("checkin", "map-pin", "Registrar asistencia", "/app/checkin", ["tecnico", "lider", "admin"]),
    ("asistencia", "clock", "Asistencia y horarios", "/app/asistencia", ["admin", "visor"]),
    ("usuarios", "user-cog", "Usuarios", "/app/planta#usuarios", ["admin"]),
    ("marca", "palette", "Marca", "/app/marca", ["admin"]),
]


def pagina_con_menu(titulo: str, contenido: str, pagina_activa: str = "", extra_scripts: str = "", icono: str = "") -> str:
    menu = json.dumps([{"id": m[0], "icon": m[1], "label": m[2], "url": m[3], "roles": m[4]} for m in MENU], ensure_ascii=False)
    roles = json.dumps(ROLES, ensure_ascii=False)
    return f"""<!DOCTYPE html>
<html lang="es"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{titulo} – JASS Trace</title>
<link rel="manifest" href="/static/manifest.json"><meta name="theme-color" content="#062F67">
<link rel="apple-touch-icon" href="/static/icons/icon-192.png">
{BASE_STYLE}
<script>
window.token = localStorage.getItem('access_token');
window.role = localStorage.getItem('role');
window.username = localStorage.getItem('username');
if (!window.token) window.location.href = '/app';
window.fetchAuth = async (url, options) => {{
  options = options || {{}};
  const res = await fetch(url, {{ ...options, headers: {{ ...(options.headers || {{}}), Authorization: 'Bearer ' + window.token }} }});
  if (res.status === 401) {{ localStorage.clear(); window.location.href = '/app'; }}
  return res;
}};
</script></head><body>
<button class="hamburger" id="hambBtn" onclick="toggleSidebar()" aria-label="Menú">☰</button>
<div class="overlay" id="overlay" onclick="toggleSidebar()"></div>
<div class="sidebar" id="sidebar">
  <div style="text-align:center;margin-bottom:14px">
    <span class="brand-chip"><img src="/static/jass-logo.png" alt="JASS Trace"></span>
    <p style="margin:8px 0 0;font-weight:700" id="sidebarUser"></p>
    <span id="sidebarRole" class="user-chip"></span>
  </div>
  <nav style="flex:1" id="navMenu"></nav>
  <div style="padding-top:12px">
    <button class="theme-toggle" onclick="toggleTheme()">🌓 Cambiar tema</button>
    <button onclick="logout()" class="logout-btn">Cerrar sesión</button>
  </div>
</div>
<div class="main-content">
  <header class="app-header"><h1 id="tituloPagina">{titulo}</h1><div class="app-header-r" id="headerDerecha"></div></header>
  <div class="app-body">{contenido}</div>
</div>
<script>
const MENU = {menu}, ROLES = {roles};
document.getElementById('sidebarUser').textContent = window.username;
document.getElementById('sidebarRole').textContent = ROLES[window.role] || window.role;
document.getElementById('navMenu').innerHTML = MENU.filter(m => m.roles.includes(window.role)).map(m =>
  `<a class="nav-item" data-id="${{m.id}}" href="${{m.url}}"><i class="ti ti-${{m.icon}}"></i><span>${{m.label}}</span></a>`).join('');
// Grupos desplegables: solo aparecen los que el rol puede ver
const navMenu = document.getElementById('navMenu');
[['Ventas','shopping-cart',['cotizaciones','pedidos','documentos']],
 ['Producción','settings',['productos','herramentales','ordenes','planeacion','paros','calidad','mantenimiento']],
 ['Inventario y envíos','truck',['compras','inventario','embarques','trazabilidad']],
 ['Catálogos','database',['clientes','proveedores','materiales','maquinas']],
 ['Administración','shield',null]].forEach(([titulo, icono, ids]) => {{
  const sueltos = ['tablero','piso','tareas','checkin'];
  const items = [...navMenu.querySelectorAll(':scope > .nav-item')].filter(a => ids ? ids.includes(a.dataset.id) : !sueltos.includes(a.dataset.id));
  if (!items.length) return;
  const g = document.createElement('details'); g.className = 'nav-grupo';
  g.innerHTML = `<summary class="nav-item"><i class="ti ti-${{icono}}"></i><span>${{titulo}}</span><i class="ti ti-chevron-down flecha"></i></summary>`;
  g.append(...items); navMenu.append(g);
}});
new MutationObserver(() => {{ const a = navMenu.querySelector('details .nav-item.active'); if (a) a.closest('details').open = true; }})
  .observe(navMenu, {{ subtree: true, attributeFilter: ['class'] }});
function marcarMenu(id) {{ document.querySelectorAll('.nav-item').forEach(a => a.classList.toggle('active', a.dataset.id === id)); }}
marcarMenu('{pagina_activa}');
function toggleSidebar() {{
  if (window.innerWidth <= 900) {{
    document.getElementById('sidebar').classList.toggle('open'); document.getElementById('overlay').classList.toggle('open');
  }} else document.body.classList.toggle('sidebar-hidden');
}}
function toggleTheme() {{ const d = document.body.classList.toggle('theme-dark'); try {{ localStorage.setItem('theme', d ? 'dark' : 'light'); }} catch (e) {{}} }}
try {{ if (localStorage.getItem('theme') !== 'light') document.body.classList.add('theme-dark'); }} catch (e) {{}}
function logout() {{ localStorage.clear(); window.location.href = '/app'; }}
</script>
{extra_scripts}
</body></html>"""
