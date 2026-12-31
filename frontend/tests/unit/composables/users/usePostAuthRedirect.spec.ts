import { beforeEach, describe, expect, it, vi } from "vitest";
import { useRoute, useRouter } from "vue-router";
import { usePostAuthRedirect } from "@/composables/users/usePostAuthRedirect";

vi.mock("vue-router", async (importOriginal) => {
  const actual = await importOriginal<typeof import("vue-router")>();
  const component = { render: () => null };
  const router = actual.createRouter({
    history: actual.createMemoryHistory(),
    routes: [
      { path: "/", name: "home", component },
      { path: "/avm", name: "avm", component },
    ],
  });
  const route = { query: {} };
  return { ...actual, useRoute: () => route, useRouter: () => router };
});

const route = useRoute();
const router = useRouter();

async function redirectWith(query: typeof route.query) {
  route.query = query;
  await usePostAuthRedirect().redirectAfterAuth();
  return router.currentRoute.value.fullPath;
}

describe("usePostAuthRedirect", () => {
  beforeEach(async () => {
    await router.push("/");
  });

  it("vuelve a la página que pidió la sesión, con su query", async () => {
    expect(await redirectWith({ redirect: "/avm?barrio=1" })).toBe(
      "/avm?barrio=1"
    );
  });

  it("sin redirect va al home", async () => {
    await router.push("/avm");
    expect(await redirectWith({})).toBe("/");
  });

  it.each([
    "https://otro.com/avm",
    "//otro.com/avm",
    "/\\otro.com/avm",
    "javascript:alert(1)",
    "/no-existe",
  ])("ignora %s y va al home", async (redirect) => {
    await router.push("/avm");
    expect(await redirectWith({ redirect })).toBe("/");
  });
});
