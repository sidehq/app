// Se toma al importar, antes de que un test active los fake timers.
const realSetTimeout = globalThis.setTimeout;

/** Espera a que terminen las promesas encadenadas: el timer corre después de todas las microtareas. */
export const flushPromises = () =>
  new Promise<void>((resolve) => realSetTimeout(resolve));
