import { describe, expect, it, vi } from "vitest";
import { usePagination } from "@/composables/shared/usePagination";

const range = (from: number, to: number) =>
  Array.from({ length: to - from + 1 }, (_, i) => from + i);

describe("usePagination", () => {
  it("corta la lista en páginas del tamaño pedido", () => {
    const p = usePagination<number>(2);
    p.setItems(range(1, 5));

    expect(p.pagedItems.value).toEqual([1, 2]);
    expect(p.total.value).toBe(5);
    expect(p.hasPrev.value).toBe(false);
    expect(p.hasNext.value).toBe(true);
  });

  it("avanza y retrocede sin pasarse de los bordes", async () => {
    const p = usePagination<number>(2);
    p.setItems(range(1, 3));

    await p.next();
    expect(p.pagedItems.value).toEqual([3]);
    expect(p.hasNext.value).toBe(false);

    await p.next();
    expect(p.page.value).toBe(2);

    p.prev();
    p.prev();
    expect(p.page.value).toBe(1);
  });

  it("setItems vuelve a la primera página", async () => {
    const p = usePagination<number>(2);
    p.setItems(range(1, 4));
    await p.next();

    p.setItems(range(10, 11));

    expect(p.page.value).toBe(1);
    expect(p.pagedItems.value).toEqual([10, 11]);
  });

  it("con hasMore pide la página siguiente al servidor al salir de la última cargada", async () => {
    const p = usePagination<number>(2);
    p.setItems(range(1, 2), true);
    const fetchMore = vi
      .fn()
      .mockResolvedValue({ items: range(3, 4), hasMore: false });

    expect(p.hasNext.value).toBe(true);
    await p.next(fetchMore);

    expect(fetchMore).toHaveBeenCalledOnce();
    expect(p.pagedItems.value).toEqual([3, 4]);
    expect(p.hasNext.value).toBe(false);
  });

  it("no pide al servidor si la página siguiente ya está cargada", async () => {
    const p = usePagination<number>(2);
    p.setItems(range(1, 4), true);
    const fetchMore = vi.fn();

    await p.next(fetchMore);

    expect(fetchMore).not.toHaveBeenCalled();
    expect(p.pagedItems.value).toEqual([3, 4]);
  });

  it("replaceCurrentPage pisa la página actual y descarta las siguientes", async () => {
    const p = usePagination<number>(2);
    p.setItems(range(1, 6));
    await p.next();

    p.replaceCurrentPage([30], true);

    expect(p.pagedItems.value).toEqual([30]);
    expect(p.total.value).toBe(3);
    expect(p.hasMore.value).toBe(true);
  });

  it("replaceCurrentPage vuelve a la página anterior si la actual quedó vacía", async () => {
    const p = usePagination<number>(2);
    p.setItems(range(1, 3));
    await p.next();

    p.replaceCurrentPage([]);

    expect(p.page.value).toBe(1);
    expect(p.pagedItems.value).toEqual([1, 2]);
  });

  it("reset deja todo vacío", () => {
    const p = usePagination<number>(2);
    p.setItems(range(1, 3), true);

    p.reset();

    expect(p.total.value).toBe(0);
    expect(p.hasMore.value).toBe(false);
    expect(p.hasNext.value).toBe(false);
  });
});
