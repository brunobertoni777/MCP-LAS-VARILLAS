/**
 * backoffice/src/carga/maquinaCarga.js
 * ─────────────────────────────────────
 * T5 — Máquina de estados pura de la carga (criterio C2).
 *
 * El reducer no conoce React, la API, el hash ni el navegador: recibe el
 * estado anterior y un evento, y devuelve el siguiente estado sin mutar.
 * Así el progreso, la pausa y la reanudación se prueban con `node --test`.
 */

function partesVacias(total = 0) {
  return {
    total,
    enviadas: 0,
    partesEnviadas: [],
    intentosPorParte: {},
    fallidas: [],
  };
}

export const estadoInicial = {
  etapa: "inactivo",
  archivo: null,
  libro: null,
  partes: partesVacias(),
  mensaje: null,
  resultado: null,
};

/**
 * Porcentaje entero de partes enviadas (0 si todavía no hay total).
 * @param {typeof estadoInicial} estado
 */
export function porcentaje(estado) {
  const { total, enviadas } = estado.partes;
  if (!total) return 0;
  return Math.round((enviadas / total) * 100);
}

/**
 * Números de parte que faltan enviar, en orden ascendente.
 * @param {typeof estadoInicial} estado
 * @returns {number[]}
 */
export function partesPendientes(estado) {
  const yaEnviadas = new Set(estado.partes.partesEnviadas);
  const pendientes = [];
  for (let numero = 1; numero <= estado.partes.total; numero += 1) {
    if (!yaEnviadas.has(numero)) pendientes.push(numero);
  }
  return pendientes;
}

export function reductorCarga(estado, evento) {
  // Volver al inicio siempre es posible (acción "Olvidar").
  if (evento?.tipo === "REINICIAR") return { ...estadoInicial };

  // Estado final: no hay ninguna transición de salida.
  if (estado.etapa === "completado") return estado;

  switch (evento?.tipo) {
    case "ARCHIVO_ANALIZADO": {
      const total = Number(evento.archivo?.totalPartes ?? 0);
      return {
        ...estadoInicial,
        archivo: evento.archivo ?? null,
        partes: partesVacias(Number.isInteger(total) && total > 0 ? total : 0),
      };
    }

    case "INICIAR": {
      if (!estado.archivo) return estado;
      if (estado.etapa !== "inactivo" && estado.etapa !== "error") return estado;
      return { ...estado, etapa: "creando", mensaje: null, resultado: null };
    }

    case "LIBRO_CREADO": {
      if (estado.etapa !== "creando") return estado;
      if (!evento.libro?.slug || !evento.libro?.cargaId) return estado;
      return {
        ...estado,
        etapa: "enviando",
        libro: { slug: evento.libro.slug, cargaId: evento.libro.cargaId },
      };
    }

    case "PARTE_ENVIADA": {
      if (estado.etapa !== "enviando") return estado;

      const parte = Number(evento.parte);
      if (!Number.isInteger(parte) || parte < 1 || parte > estado.partes.total) {
        return estado;
      }
      if (estado.partes.partesEnviadas.includes(parte)) return estado;

      const partesEnviadas = [...estado.partes.partesEnviadas, parte].sort(
        (a, b) => a - b,
      );
      const intentosPorParte = { ...estado.partes.intentosPorParte };
      delete intentosPorParte[parte];

      return {
        ...estado,
        partes: {
          ...estado.partes,
          partesEnviadas,
          enviadas: partesEnviadas.length,
          intentosPorParte,
          fallidas: estado.partes.fallidas.filter((numero) => numero !== parte),
        },
      };
    }

    case "PARTE_FALLIDA": {
      if (estado.etapa !== "enviando") return estado;

      const parte = Number(evento.parte);
      if (!Number.isInteger(parte) || parte < 1 || parte > estado.partes.total) {
        return estado;
      }

      return {
        ...estado,
        partes: {
          ...estado.partes,
          intentosPorParte: {
            ...estado.partes.intentosPorParte,
            [parte]: (estado.partes.intentosPorParte[parte] ?? 0) + 1,
          },
          fallidas: estado.partes.fallidas.includes(parte)
            ? estado.partes.fallidas
            : [...estado.partes.fallidas, parte],
        },
      };
    }

    case "ENVIO_PAUSADO":
      return { ...estado, etapa: "pausado", mensaje: evento.mensaje ?? null };

    case "REANUDAR": {
      if (estado.etapa !== "pausado") return estado;
      return { ...estado, etapa: "enviando", mensaje: null };
    }

    case "FINALIZANDO": {
      if (estado.etapa !== "enviando") return estado;
      if (estado.partes.total === 0) return estado;
      if (estado.partes.enviadas !== estado.partes.total) return estado;
      return { ...estado, etapa: "finalizando" };
    }

    case "COMPLETADO": {
      if (estado.etapa !== "finalizando") return estado;
      return { ...estado, etapa: "completado", resultado: evento.resultado ?? null };
    }

    case "ERROR":
      return {
        ...estado,
        etapa: "error",
        mensaje: evento.mensaje ?? "Ocurrió un error inesperado.",
      };

    default:
      return estado;
  }
}
