/**
 * backoffice/src/componentes/BarraProgreso.jsx
 * ───────────────────────────────────────────
 * Progreso de la carga (C2). Presentacional y accesible: usa <progress> nativo
 * y anuncia los cambios con `aria-live`.
 */
import { porcentaje as calcularPorcentaje } from "../carga/maquinaCarga.js";

export default function BarraProgreso({ estado }) {
  const { enviadas, total } = estado.partes;
  const porcentaje = calcularPorcentaje(estado);

  return (
    <section aria-labelledby="progreso-titulo">
      <h2 id="progreso-titulo">Progreso de la carga</h2>

      <progress
        value={enviadas}
        max={total || 1}
        aria-valuemin={0}
        aria-valuemax={total}
        aria-valuenow={enviadas}
        aria-valuetext={`${enviadas} de ${total} partes`}
      />
      <p aria-live="polite">
        {enviadas} de {total} partes enviadas ({porcentaje} %)
      </p>

      {estado.mensaje && <p role="alert">{estado.mensaje}</p>}
    </section>
  );
}
