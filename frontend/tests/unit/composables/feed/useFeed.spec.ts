import { beforeEach, describe, expect, it, vi } from "vitest";
import * as propertiesApi from "@/api/properties";
import { buildNeighborhoodMap } from "@/composables/catalog/useNeighborhoodLookup";
import { useFeed } from "@/composables/feed/useFeed";
import type { PropertyCard } from "@/types/feed/cards";
import type { UserInterests } from "@/types/users/interests";

const userStore = vi.hoisted(() => ({
  userInterests: {
    localities: [],
    neighborhoods: {},
    properties: {},
  } as UserInterests,
}));

vi.mock("@/api/properties", () => ({ getFeed: vi.fn() }));
vi.mock("@/stores/user", () => ({ useUserStore: () => userStore }));
vi.mock("@/composables/catalog/useNeighborhoodLookup", () => ({
  buildNeighborhoodMap: vi.fn(),
}));

const getFeed = vi.mocked(propertiesApi.getFeed);
const lookup = vi.mocked(buildNeighborhoodMap);

function card(id: string, cityId = "bogota"): PropertyCard {
  return {
    id,
    property_type: "apartment",
    listing_type: "sale",
    status: "active",
    price: 1,
    currency: "COP",
    area_m2: 1,
    bedrooms: 1,
    bathrooms: 1,
    parking_spots: 0,
    is_promoted: false,
    location: {
      neighborhood_id: "n",
      city_id: cityId,
      latitude: null,
      longitude: null,
    },
    images: [],
  };
}

const page = (ids: string[], next_cursor: string | null = null) => ({
  items: ids.map((id) => card(id)),
  next_cursor,
});

const ids = (cards: PropertyCard[]) => cards.map((c) => c.id);

beforeEach(() => {
  userStore.userInterests = {
    localities: [],
    neighborhoods: {},
    properties: {},
  };
  lookup.mockResolvedValue({});
});

describe("useFeed", () => {
  it("load trae la primera página con las preferencias y filtros que recibe", async () => {
    getFeed.mockResolvedValue(page(["a", "b"], "c1"));
    const feed = useFeed();

    await feed.load({ city_ids: ["bogota"] }, { min_price: 100 });

    expect(getFeed).toHaveBeenCalledWith({
      city_ids: ["bogota"],
      min_price: 100,
    });
    expect(ids(feed.data.value)).toEqual(["a", "b"]);
    expect(feed.nextCursor.value).toBe("c1");
    expect(feed.isFirstPage.value).toBe(true);
    expect(feed.loading.value).toBe(false);
  });

  it("sin preferencias usa los intereses del usuario", async () => {
    userStore.userInterests = {
      localities: ["bogota"],
      neighborhoods: { bogota: ["chapinero", "usaquen"] },
      properties: { bogota: ["apartment"] },
    };
    getFeed.mockResolvedValue(page([]));
    const feed = useFeed();

    await feed.load();

    expect(getFeed).toHaveBeenCalledWith({
      city_ids: ["bogota"],
      neighborhood_ids: ["chapinero", "usaquen"],
      property_types: ["apartment"],
    });
  });

  it("sin preferencias ni intereses pide el feed sin filtros", async () => {
    getFeed.mockResolvedValue(page([]));
    const feed = useFeed();

    await feed.load();

    expect(getFeed).toHaveBeenCalledWith({});
  });

  it("arma el mapa de barrios con las ciudades de la página", async () => {
    lookup.mockResolvedValue({ chapinero: "Chapinero" });
    getFeed.mockResolvedValue({
      items: [card("a", "bogota"), card("b", "medellin"), card("c", "bogota")],
      next_cursor: null,
    });
    const feed = useFeed();

    await feed.load();

    expect(lookup).toHaveBeenCalledWith(["bogota", "medellin"]);
    expect(feed.neighborhoodLookup.value).toEqual({ chapinero: "Chapinero" });
  });

  it("loadNext pide con el cursor y conserva los filtros del load", async () => {
    getFeed.mockResolvedValueOnce(page(["a"], "c1"));
    const feed = useFeed();
    await feed.load({ city_ids: ["bogota"] }, { bedrooms: 2 });

    getFeed.mockResolvedValueOnce(page(["b"], "c2"));
    await feed.loadNext("c1");

    expect(getFeed).toHaveBeenLastCalledWith({
      city_ids: ["bogota"],
      bedrooms: 2,
      cursor: "c1",
    });
    expect(ids(feed.data.value)).toEqual(["b"]);
    expect(feed.nextCursor.value).toBe("c2");
    expect(feed.isFirstPage.value).toBe(false);
  });

  it("loadPrev vuelve a la página anterior desde el cache", async () => {
    getFeed
      .mockResolvedValueOnce(page(["a"], "c1"))
      .mockResolvedValueOnce(page(["b"], "c2"))
      .mockResolvedValueOnce(page(["c"], null));
    const feed = useFeed();
    await feed.load();
    await feed.loadNext("c1");
    await feed.loadNext("c2");

    await feed.loadPrev();
    expect(ids(feed.data.value)).toEqual(["b"]);
    expect(feed.nextCursor.value).toBe("c2");

    await feed.loadPrev();
    expect(ids(feed.data.value)).toEqual(["a"]);
    expect(feed.isFirstPage.value).toBe(true);

    expect(getFeed).toHaveBeenCalledTimes(3);
  });

  it("volver a avanzar a una página ya vista no la pide de nuevo", async () => {
    getFeed
      .mockResolvedValueOnce(page(["a"], "c1"))
      .mockResolvedValueOnce(page(["b"], null));
    const feed = useFeed();
    await feed.load();
    await feed.loadNext("c1");
    await feed.loadPrev();

    await feed.loadNext("c1");

    expect(getFeed).toHaveBeenCalledTimes(2);
    expect(ids(feed.data.value)).toEqual(["b"]);
    expect(feed.isFirstPage.value).toBe(false);
  });

  it("loadPrev en la primera página no cambia nada", async () => {
    getFeed.mockResolvedValue(page(["a"], "c1"));
    const feed = useFeed();
    await feed.load();

    await feed.loadPrev();

    expect(ids(feed.data.value)).toEqual(["a"]);
  });

  it("un nuevo load descarta el cache y la pila de páginas", async () => {
    getFeed
      .mockResolvedValueOnce(page(["a"], "c1"))
      .mockResolvedValueOnce(page(["b"], null))
      .mockResolvedValueOnce(page(["x"], "c1"))
      .mockResolvedValueOnce(page(["y"], null));
    const feed = useFeed();
    await feed.load();
    await feed.loadNext("c1");

    await feed.load({ city_ids: ["medellin"] });
    expect(feed.isFirstPage.value).toBe(true);

    await feed.loadNext("c1");
    expect(ids(feed.data.value)).toEqual(["y"]);
    expect(getFeed).toHaveBeenCalledTimes(4);
  });

  it("si el feed falla muestra una página vacía", async () => {
    getFeed.mockRejectedValue(new Error("network"));
    const feed = useFeed();

    await feed.load();

    expect(feed.data.value).toEqual([]);
    expect(feed.nextCursor.value).toBeNull();
    expect(feed.loading.value).toBe(false);
  });
});
