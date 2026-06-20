"""Inicio de sesion UNICO en Computrabajo (guarda la sesion en disco).

Ejecuta esto UNA vez antes de usar el bot de Telegram:
    .venv\\Scripts\\python.exe -m src.login

Abre Chromium, inicias sesion a mano, y la sesion queda guardada en
playwright_user_data/. Despues el bot puede postular headless sin pedir clave.
"""
from .adapters.computrabajo import ComputrabajoAdapter


def main() -> None:
    print("Abriendo Computrabajo para iniciar sesion...")
    with ComputrabajoAdapter(headless=False) as adapter:
        adapter.asegurar_login()
        # Verificacion fiable (pagina protegida del candidato)
        if adapter.esta_logueado():
            print("\n✅ Sesion guardada correctamente. Ya puedes usar el bot.")
        else:
            print("\n⚠️ No detecte la sesion. Verifica que iniciaste sesion antes "
                  "de presionar ENTER. Puedes volver a correr este comando.")


if __name__ == "__main__":
    main()
