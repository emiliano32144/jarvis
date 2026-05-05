#!/usr/bin/env python3
"""
ZORRO - Test Suite
Verifica que todo está configurado correctamente antes de arrancar
"""

import sys
import io
from pathlib import Path

# Forzar UTF-8 en Windows
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

sys.path.insert(0, str(Path(__file__).parent))


def test_dependencies():
    print("\n[TEST] Dependencias Python...")
    packages = {
        "requests": "Ollama API",
        "rich": "Terminal UI",
        "psutil": "Monitor sistema",
        "pydantic": "Validación datos",
        "dotenv": "Variables de entorno",
    }
    ok = True
    for pkg, desc in packages.items():
        try:
            __import__(pkg)
            print(f"  ✓ {pkg:<20} ({desc})")
        except ImportError:
            print(f"  ✗ {pkg:<20} — NO INSTALADO")
            ok = False
    return ok


def test_directories():
    print("\n[TEST] Directorios...")
    dirs = ["cerebro", "interfaz", "config", "data", "logs", "models"]
    ok = True
    for d in dirs:
        p = Path(d)
        if p.exists():
            print(f"  ✓ {d}/")
        else:
            print(f"  ✗ {d}/ — no encontrado")
            ok = False
    return ok


def test_imports():
    print("\n[TEST] Imports del proyecto...")
    try:
        from config.config import PROJECT_ROOT, OLLAMA_HOST, OLLAMA_MODEL_PRIMARY
        print("  ✓ config.config")
        from cerebro.llm_engine import Cerebro
        print("  ✓ cerebro.llm_engine")
        from interfaz.tui import ZorroUI
        print("  ✓ interfaz.tui")
        return True
    except ImportError as e:
        print(f"  ✗ Error de import: {e}")
        return False


def test_ollama():
    print("\n[TEST] Conexión con Ollama...")
    try:
        from config.config import OLLAMA_HOST
        from cerebro.llm_engine import Cerebro

        cerebro = Cerebro(host=OLLAMA_HOST)
        status = cerebro.get_status()

        if status["connected"]:
            print(f"  ✓ Ollama en {OLLAMA_HOST}")
            if status["available_models"]:
                print(f"    Modelos: {', '.join(status['available_models'][:3])}")
            return True
        else:
            print("  ⚠ Ollama no responde")
            print("    Ejecuta en otra terminal: ollama serve")
            return False
    except Exception as e:
        print(f"  ✗ Error: {e}")
        return False


def main():
    print("\n" + "=" * 50)
    print("  ZORRO — TEST SUITE")
    print("=" * 50)

    results = {
        "Dependencias": test_dependencies(),
        "Directorios":  test_directories(),
        "Imports":      test_imports(),
        "Ollama":       test_ollama(),
    }

    print("\n" + "=" * 50)
    print("  RESULTADOS")
    print("=" * 50)

    for name, passed in results.items():
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"  {name:<20} {status}")

    passed = sum(results.values())
    total = len(results)
    print(f"\n  {passed}/{total} tests pasados")
    print("=" * 50)

    if passed == total:
        print("\n✓ Todo listo. Ejecuta: python main.py\n")
        return 0
    else:
        print("\n✗ Revisa los errores arriba\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
