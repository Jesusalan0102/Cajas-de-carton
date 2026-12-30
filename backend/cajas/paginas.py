"""Acceso y pantalla principal. La pantalla de planta es una sola página que carga static/planta.js."""
from fastapi import APIRouter
from fastapi.responses import HTMLResponse, RedirectResponse

from cajas.layout import pagina_con_menu

router = APIRouter()


@router.get("/", include_in_schema=False)
def inicio():
    return RedirectResponse("/app")


@router.get("/app/planta", response_class=HTMLResponse)
def planta():
    return pagina_con_menu("Planta", '<div id="vista"></div><div class="modal" id="modal"><div class="modal-content" id="modalCuerpo"></div></div>',
                           extra_scripts='<link rel="stylesheet" href="/static/planta.css?v=1"><script src="/static/planta.js?v=2"></script><script src="/static/tareas.js?v=1"></script><script src="/static/evidencias.js?v=1"></script><script src="/static/extras.js?v=1"></script><link rel="manifest" href="/static/manifest.json">')


@router.get("/app", response_class=HTMLResponse)
async def login():
    return """
    <!DOCTYPE html>
    <html lang="es">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>JASS Trace – Login</title>
        <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap" rel="stylesheet">
        <style>
            * { box-sizing: border-box; font-family: 'Inter', system-ui, sans-serif; }
            body { -webkit-font-smoothing: antialiased; -moz-osx-font-smoothing: grayscale; background: linear-gradient(135deg, #EEF2F9 0%, #F5F7FB 60%, #EAF0FB 100%); min-height: 100vh; display: flex; align-items: center; justify-content: center; margin: 0; padding: 20px; }
            .login-card { background: white; padding: 40px 32px; border-radius: 20px; box-shadow: 0 12px 40px rgba(0,43,91,0.18); max-width: 400px; width: 100%; text-align: center; }
            .login-card img { width: 170px; max-width: 100%; border-radius: 50%; margin-bottom: 20px; }
            .login-card h2 { color: #002B5B; font-weight: 800; font-size: 1.5rem; margin-bottom: 4px; }
            .login-card p { color: #6b7280; font-size: 0.9rem; margin-bottom: 24px; }
            input { border: 1px solid #d1d5db; border-radius: 10px; padding: 12px; width: 100%; margin-bottom: 16px; font-size: 16px; transition: border-color 0.2s; }
            input:focus { outline: none; border-color: #0057A8; box-shadow: 0 0 0 3px rgba(0,87,168,0.1); }
            .btn-primary { background: linear-gradient(135deg, #002B5B 0%, #0057A8 100%); color: white; border: none; border-radius: 10px; padding: 14px; width: 100%; font-weight: 700; font-size: 1rem; cursor: pointer; transition: transform 0.2s; }
            .btn-primary:hover { transform: translateY(-2px); }
            #errorMsg { color: #dc2626; font-size: 0.85rem; min-height: 20px; }
            .login-card .jass-firma { display: flex; align-items: center; justify-content: center; gap: 10px; margin-top: 22px; padding-top: 16px; border-top: 1px solid #e5e9f2; text-decoration: none; color: #6b7280; font-size: 0.7rem; letter-spacing: 0.14em; }
            .login-card .jass-firma img { width: 34px; height: 34px; margin: 0; border-radius: 50%; }
            .login-card .jass-firma b { color: #5b93c4; font-weight: 800; }
            .login-card .jass-firma:hover b { color: #3f7fb8; }

            #splashScreen {
                position: fixed; inset: 0; z-index: 9999;
                background: linear-gradient(160deg, #002B5B 0%, #01418a 55%, #0057A8 100%);
                display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 18px;
            }
            #splashScreen span {
                color: white; font-weight: 800; font-size: 1.15rem; letter-spacing: 0.06em; text-transform: uppercase;
                opacity: 0; transform: translateY(10px);
                animation: splashTextIn 0.9s ease-out 0.3s forwards;
            }
            @keyframes splashTextIn { to { opacity: 1; transform: translateY(0); } }
        </style>
    </head>
    <body>
        <div id="splashScreen" aria-hidden="true">
            <span>JASS Trace</span>
        </div>
        <div class="login-card">
            <img src="/static/jass-logo.png">
            <h2>Planta de cartón</h2>
            <p>Panel de Acceso</p>
            <form id="loginForm">
                <input type="text" id="username" placeholder="Usuario" required autocomplete="off">
                <input type="password" id="password" placeholder="Contraseña" required>
                <p id="errorMsg"></p>
                <button type="submit" class="btn-primary">Ingresar al Sistema</button>
            </form>
            <a class="jass-firma" href="https://jass-solutions.netlify.app" target="_blank" rel="noopener" aria-label="Designed by JASS Solutions">
                <img src="/static/jass-solutions-logo.png" alt="JASS Solutions" width="34" height="34">
                <span>DESIGNED BY <b>JASS SOLUTIONS</b></span>
            </a>
        </div>
        <script>
            document.getElementById('loginForm').addEventListener('submit', async (e) => {
                e.preventDefault();
                const username = document.getElementById('username').value.trim();
                const password = document.getElementById('password').value.trim();
                const errorEl = document.getElementById('errorMsg');
                errorEl.textContent = '';
                try {
                    const res = await fetch('/api/auth/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ username, password }) });
                    if (!res.ok) throw new Error('Credenciales incorrectas');
                    const data = await res.json();
                    localStorage.setItem('access_token', data.access_token);
                    localStorage.setItem('role', data.role);
                    localStorage.setItem('username', data.username);
                    window.location.href = data.role === 'tecnico' ? '/app/planta#piso' : '/app/planta#tablero';
                } catch (err) { errorEl.textContent = err.message; }
            });

            (function () {
                var splash = document.getElementById('splashScreen');
                if (!splash) return;
                setTimeout(function () {
                    splash.style.transition = 'opacity 0.8s ease, visibility 0.8s ease';
                    splash.style.opacity = '0';
                    splash.style.visibility = 'hidden';
                    setTimeout(function () { splash.remove(); }, 850);
                }, 2600);
            })();
        </script>
    </body>
    </html>
    """
