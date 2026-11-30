/**
 * backoffice/src/pantallas/PantallaClave.jsx
 * ──────────────────────────────────────────
 * T3 — Acceso al backoffice con la clave de administración.
 * La validación real la hace `App` con la primera petición a la API; si esa
 * petición responde 401, esta pantalla recibe `mensajeError`.
 */
import { useState } from "react";

export default function PantallaClave({ onIngresar, mensajeError = null, deshabilitado = false }) {
  const [valor, setValor] = useState("");

  function manejarEnvio(evento) {
    evento.preventDefault();
    const limpia = valor.trim();
    if (!limpia || deshabilitado) return;
    onIngresar(limpia);
    setValor("");
  }

  return (
    <main>
      <h1>Backoffice — Las Varillas</h1>
      <p>Ingresá la clave de administrador para continuar.</p>

      <form onSubmit={manejarEnvio}>
        <label htmlFor="clave-admin">Clave de administrador</label>
        <input
          id="clave-admin"
          name="clave-admin"
          type="password"
          autoComplete="current-password"
          value={valor}
          onChange={(evento) => setValor(evento.target.value)}
          disabled={deshabilitado}
          required
        />
        <button type="submit" disabled={deshabilitado}>
          {deshabilitado ? "Verificando…" : "Ingresar"}
        </button>
      </form>

      {mensajeError && <p role="alert">{mensajeError}</p>}
    </main>
  );
}
