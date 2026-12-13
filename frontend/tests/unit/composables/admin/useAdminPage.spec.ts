import { describe, expect, it, vi } from "vitest";
import { useAdminPage } from "@/composables/admin/useAdminPage";
import type { AdminPage, PageParams } from "@/types/shared/pagination";
import { logger } from "@/utils/logger";

type Row = { id: string };

function adminPage(current: number, totalPages: number, ids: string[]) {
  return {
    items: ids.map((id) => ({ id })),
    total_items: totalPages * 2,
    total_pages: totalPages,
    current_page: current,
    items_per_page: 2,
  };
}

function setup() {
  const fetch =
    vi.fn<
      (
        page: PageParams,
        filters: Record<string, string>
      ) => Promise<AdminPage<Row>>
    >();
  const admin = useAdminPage({
    fetch,
    pageSize: 2,
    errorMessage: "No se pudo cargar",
  });
  return { fetch, admin };
}

describe("useAdminPage", () => {
  it("load pide la primera página con los filtros y expone las filas", async () => {
    const { fetch, admin } = setup();
    fetch.mockResolvedValue(adminPage(1, 3, ["a", "b"]));

    await admin.load({ status: "active" });

    expect(fetch).toHaveBeenCalledWith(
      { page: 1, page_size: 2 },
      { status: "active" }
    );
    expect(admin.rows.value).toEqual([{ id: "a" }, { id: "b" }]);
    expect(admin.totalItems.value).toBe(6);
    expect(admin.range.value).toEqual({ from: 1, to: 2 });
    expect(admin.hasPrev.value).toBe(false);
    expect(admin.hasNext.value).toBe(true);
    expect(admin.loading.value).toBe(false);
  });

  it("next y prev piden la página vecina con los mismos filtros", async () => {
    const { fetch, admin } = setup();
    fetch.mockResolvedValueOnce(adminPage(1, 2, ["a", "b"]));
    await admin.load({ q: "chapinero" });

    fetch.mockResolvedValueOnce(adminPage(2, 2, ["c"]));
    await admin.next();

    expect(fetch).toHaveBeenLastCalledWith(
      { page: 2, page_size: 2 },
      { q: "chapinero" }
    );
    expect(admin.range.value).toEqual({ from: 3, to: 3 });
    expect(admin.hasNext.value).toBe(false);

    fetch.mockResolvedValueOnce(adminPage(1, 2, ["a", "b"]));
    await admin.prev();

    expect(fetch).toHaveBeenLastCalledWith(
      { page: 1, page_size: 2 },
      { q: "chapinero" }
    );
  });

  it("next y prev no piden nada en los bordes", async () => {
    const { fetch, admin } = setup();
    fetch.mockResolvedValue(adminPage(1, 1, ["a"]));
    await admin.load({});

    await admin.next();
    await admin.prev();

    expect(fetch).toHaveBeenCalledOnce();
  });

  it("reload vuelve a pedir la página actual", async () => {
    const { fetch, admin } = setup();
    fetch.mockResolvedValueOnce(adminPage(1, 3, ["a", "b"]));
    await admin.load({});
    fetch.mockResolvedValueOnce(adminPage(2, 3, ["c", "d"]));
    await admin.next();

    fetch.mockResolvedValueOnce(adminPage(2, 3, ["c"]));
    await admin.reload();

    expect(fetch).toHaveBeenLastCalledWith({ page: 2, page_size: 2 }, {});
    expect(admin.rows.value).toEqual([{ id: "c" }]);
  });

  it("si el fetch falla deja el mensaje y vacía la página", async () => {
    const { fetch, admin } = setup();
    fetch.mockResolvedValueOnce(adminPage(1, 2, ["a", "b"]));
    await admin.load({});

    fetch.mockRejectedValueOnce(new Error("network"));
    await admin.next();

    expect(admin.error.value).toBe("No se pudo cargar");
    expect(admin.rows.value).toEqual([]);
    expect(admin.range.value).toEqual({ from: 0, to: 0 });
    expect(admin.loading.value).toBe(false);
    expect(logger.error).toHaveBeenCalled();
  });

  it("un fetch exitoso limpia el error anterior", async () => {
    const { fetch, admin } = setup();
    fetch.mockRejectedValueOnce(new Error("network"));
    await admin.load({});

    fetch.mockResolvedValueOnce(adminPage(1, 1, ["a"]));
    await admin.load({});

    expect(admin.error.value).toBeNull();
  });
});
