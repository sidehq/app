import { describe, expect, it } from "vitest";
import { nextTick, ref } from "vue";
import { useRowSelection } from "@/composables/admin/useRowSelection";

const rows = (...ids: string[]) => ids.map((id) => ({ id }));

describe("useRowSelection", () => {
  it("arranca en la primera fila", () => {
    const { selectedId } = useRowSelection(ref(rows("a", "b")));

    expect(selectedId.value).toBe("a");
  });

  it("sin filas no hay selección", () => {
    const { selectedId } = useRowSelection(ref(rows()));

    expect(selectedId.value).toBeNull();
  });

  it("mantiene la fila elegida si sigue en la lista", async () => {
    const list = ref(rows("a", "b"));
    const { selectedId } = useRowSelection(list);
    selectedId.value = "b";

    list.value = rows("c", "b");
    await nextTick();

    expect(selectedId.value).toBe("b");
  });

  it("vuelve a la primera si la elegida sale de la lista", async () => {
    const list = ref(rows("a", "b"));
    const { selectedId } = useRowSelection(list);
    selectedId.value = "b";

    list.value = rows("c", "d");
    await nextTick();

    expect(selectedId.value).toBe("c");
  });

  it("queda en null si la lista se vacía", async () => {
    const list = ref(rows("a"));
    const { selectedId } = useRowSelection(list);

    list.value = [];
    await nextTick();

    expect(selectedId.value).toBeNull();
  });

  it("usa la key que se le pasa", () => {
    const promotions = ref([{ property_id: "p1" }, { property_id: "p2" }]);

    const { selectedId } = useRowSelection(
      promotions,
      (row) => row.property_id
    );

    expect(selectedId.value).toBe("p1");
  });
});
