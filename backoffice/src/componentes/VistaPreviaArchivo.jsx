/**
 * backoffice/src/componentes/VistaPreviaArchivo.jsx
 * ────────────────────────────────────────────────
 * T4 — Presentación del análisis de un .txt (criterio C1).
 * Solo pinta lo que recibe; no lee archivos ni llama a la API.
 */
export default function VistaPreviaArchivo({ analisis }) {
  if (!analisis) return null;

  return (
    <section aria-labelledby="vista-previa-titulo">
      <h2 id="vista-previa-titulo">Vista previa del archivo</h2>

      <dl>
        <dt>Archivo</dt>
        <dd>{analisis.nombre}</dd>

        <dt>Tamaño</dt>
        <dd>{analisis.tamanoLegible}</dd>

        <dt>Partes a enviar</dt>
        <dd>{analisis.totalPartes}</dd>
      </dl>

      {analisis.avisoCodificacion && (
        <p role="alert">
          El archivo parece tener un problema de codificación (BOM o caracteres de
          reemplazo). Revisalo antes de cargarlo.
        </p>
      )}
    </section>
  );
}
