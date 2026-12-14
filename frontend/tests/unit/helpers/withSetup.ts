import { createApp } from "vue";

/** Corre el composable dentro de un componente montado, para los que usan onMounted y compañía. */
export function withSetup<T>(composable: () => T) {
  // setup corre sincrónico dentro de mount, así que result ya está asignado al volver.
  let result!: T;
  const app = createApp({
    setup() {
      result = composable();
      return () => null;
    },
  });
  app.mount(document.createElement("div"));
  return { result, unmount: () => app.unmount() };
}
