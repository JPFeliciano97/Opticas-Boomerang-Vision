"""
Piezas de interfaz hechas a mano con st.components.v2.

Se registran una sola vez por proceso: este módulo se importa una vez,
aunque app.py se vuelva a ejecutar en cada interacción (registrar dentro
de app.py repetiría el registro en cada clic).
"""
import streamlit as st

# El mismo ícono de WhatsApp que el botón verde de Control de Trabajos.
ICONO_WHATSAPP = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" '
    'fill="currentColor" aria-hidden="true">'
    '<path d="M17.472 14.382c-.297-.149-1.758-.867-2.03-.967-.273-.099-.471-.148-.67.15-.197.297'
    '-.767.966-.94 1.164-.173.199-.347.223-.644.075-.297-.15-1.255-.463-2.39-1.475-.883-.788-1.48'
    '-1.761-1.653-2.059-.173-.297-.018-.458.13-.606.134-.133.298-.347.446-.52.149-.174.198-.298.298'
    '-.497.099-.198.05-.371-.025-.52-.075-.149-.669-1.612-.916-2.207-.242-.579-.487-.5-.669-.51-.173'
    '-.008-.371-.01-.57-.01-.198 0-.52.074-.792.372-.272.297-1.04 1.016-1.04 2.479 0 1.462 1.065'
    ' 2.875 1.213 3.074.149.198 2.096 3.2 5.077 4.487.709.306 1.262.489 1.694.625.712.227 1.36.195'
    ' 1.871.118.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289.173-1.413-.074-.124-.272-.198'
    '-.57-.347z"/>'
    '<path d="M12 0C5.373 0 0 5.373 0 12c0 2.123.554 4.116 1.524 5.845L0 24l6.318-1.508A11.95'
    ' 11.95 0 0012 24c6.627 0 12-5.373 12-12S18.627 0 12 0zm0 21.818a9.808 9.808 0 01-5.032'
    '-1.388l-.36-.214-3.733.891.939-3.618-.236-.374A9.808 9.808 0 012.182 12C2.182 6.575 6.575'
    ' 2.182 12 2.182S21.818 6.575 21.818 12 17.425 21.818 12 21.818z"/></svg>')

_CSS_WA = """
:host { display: block; }
a.wa {
  display: flex; align-items: center; justify-content: center; gap: 8px;
  width: 100%; box-sizing: border-box; min-height: 40px; padding: 8px 12px;
  border: 1.5px solid #1a7f37; border-radius: 8px;
  background: #1a7f37; color: #ffffff; text-decoration: none;
  font: 700 0.92rem/1.25 "Source Sans Pro", "Source Sans 3", system-ui, sans-serif;
  box-shadow: 0 2px 6px rgba(37, 211, 102, 0.30);
  transition: background .15s ease, box-shadow .15s ease, transform .15s ease;
}
a.wa:hover { background: #15692e; box-shadow: 0 4px 12px rgba(37, 211, 102, 0.38); transform: translateY(-1px); }
a.wa:active { transform: translateY(0); }
a.wa:focus-visible { outline: 2px solid #d50000; outline-offset: 2px; }
a.wa.hecho { background: #ffffff; color: #1a7f37; box-shadow: none; }
a.wa.hecho:hover { background: #effaf2; }
@media (prefers-reduced-motion: reduce) { a.wa { transition: none; } a.wa:hover { transform: none; } }
"""

# Al tocarlo se abre WhatsApp (la navegación normal del enlace, en otra
# pestaña o en la aplicación del teléfono) y, a la vez, se avisa a Python
# para anotar que se le escribió. El texto va con textContent: nunca como
# HTML.
_JS_WA = """
export default function (component) {
  const { data, setTriggerValue, parentElement } = component;
  let a = parentElement.querySelector('a.wa');
  if (!a) {
    a = document.createElement('a');
    a.className = 'wa';
    a.target = '_blank';
    a.rel = 'noopener noreferrer';
    a.innerHTML = data.icono + '<span></span>';
    parentElement.appendChild(a);
  }
  a.href = String(data.url || '').startsWith('https://wa.me/') ? data.url : '#';
  a.classList.toggle('hecho', !!data.hecho);
  a.querySelector('span').textContent = data.texto || 'WhatsApp';
  a.title = data.ayuda || '';
  a.onclick = () => { setTriggerValue('abierto', Date.now()); };
}
"""

try:
    _boton_wa = st.components.v2.component("bv_whatsapp_anotado", css=_CSS_WA, js=_JS_WA)
except Exception:   # sin components.v2: se usa el link_button de siempre
    _boton_wa = None


def boton_whatsapp(texto, url, key, al_abrir=None, hecho=False, ayuda=""):
    """
    El botón de WhatsApp que, al tocarlo, abre el chat y llama a
    `al_abrir()` (en el CRM: anota que se le escribió). Devuelve True si
    se dibujó el botón que avisa; False si cayó al link_button normal
    (entonces quien llama sigue ofreciendo «Ya le escribí»).
    """
    if _boton_wa is None:
        st.link_button(texto, url, width="stretch", help=ayuda or None)
        return False
    _boton_wa(data={"texto": texto, "url": url, "icono": ICONO_WHATSAPP,
                    "hecho": bool(hecho), "ayuda": ayuda},
              key=key, on_abierto_change=al_abrir or (lambda: None), height="content")
    return True
