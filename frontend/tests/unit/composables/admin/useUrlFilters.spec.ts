import { beforeEach, describe, expect, it, vi } from "vitest";
import { nextTick } from "vue";
import { useRoute, useRouter } from "vue-router";
import { useUrlFilters } from "@/composables/admin/useUrlFilters";
import type { AdminFilterDefinition } from "@/types/admin/filters";

vi.mock("vue-router", async () => {
  const { reactive } = await import("vue");
  const route = reactive({ query: {} });
  const router = { push: vi.fn() };
  return { useRoute: () => route, useRouter: () => router };
});

const route = useRoute();
const push = vi.mocked(useRouter().push);

const FILTERS: readonly AdminFilterDefinition[] = [
  {
    key: "status",
    label: "Estado",
    options: { active: "Activa", draft: "Borrador" },
  },
  {
    key: "city_id",
    label: "Ciudad",
    type: "async-select",
    loadOptions: vi.fn(),
  },
  { key: "q", label: "Buscar", type: "search" },
];

beforeEach(() => {
  route.query = {};
});

describe("useUrlFilters", () => {
  it("entrega los filtros de la URL apenas arranca", () => {
    route.query = { status: "active", q: "norte" };
    const onChange = vi.fn();

    useUrlFilters(FILTERS, onChange);

    expect(onChange).toHaveBeenCalledWith({ status: "active", q: "norte" });
  });

  it("descarta keys desconocidas, valores fuera del enum, vacíos y repetidos", () => {
    route.query = {
      status: "banana",
      q: "",
      city_id: ["a", "b"],
      page: "3",
    };
    const onChange = vi.fn();

    const { urlFilters } = useUrlFilters(FILTERS, onChange);

    expect(urlFilters.value).toEqual({});
    expect(onChange).toHaveBeenCalledWith({});
  });

  it("los selects async y la búsqueda pasan sin enum", () => {
    route.query = { city_id: "bogota", q: "calle 100" };

    const { urlFilters } = useUrlFilters(FILTERS, vi.fn());

    expect(urlFilters.value).toEqual({ city_id: "bogota", q: "calle 100" });
  });

  it("avisa cuando la URL cambia", async () => {
    const onChange = vi.fn();
    useUrlFilters(FILTERS, onChange);

    route.query = { status: "draft" };
    await nextTick();

    expect(onChange).toHaveBeenLastCalledWith({ status: "draft" });
    expect(onChange).toHaveBeenCalledTimes(2);
  });

  it("pushFilters escribe los filtros en la URL con push", () => {
    const { pushFilters } = useUrlFilters(FILTERS, vi.fn());

    pushFilters({ status: "active" });

    expect(push).toHaveBeenCalledWith({ query: { status: "active" } });
  });
});
