// @vitest-environment happy-dom
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { useRoute, useRouter } from "vue-router";
import * as usersApi from "@/api/users";
import { useReactivateAccount } from "@/composables/users/useReactivateAccount";
import { axiosError } from "../../helpers/axiosError";
import { flushPromises } from "../../helpers/flushPromises";
import { withSetup } from "../../helpers/withSetup";

vi.mock("vue-router", () => {
  const route = { query: {} };
  const router = { replace: vi.fn() };
  return { useRoute: () => route, useRouter: () => router };
});
vi.mock("@/api/users", () => ({
  confirmReactivation: vi.fn(),
  requestReactivation: vi.fn(),
}));

const route = useRoute();
const replace = vi.mocked(useRouter().replace);
const confirmReactivation = vi.mocked(usersApi.confirmReactivation);
const requestReactivation = vi.mocked(usersApi.requestReactivation);

beforeEach(() => {
  route.query = {};
  vi.useFakeTimers();
});

afterEach(() => {
  vi.useRealTimers();
});

describe("useReactivateAccount con token", () => {
  beforeEach(() => {
    route.query = { token: "tok" };
  });

  it("saca el token de la URL y confirma al montar", async () => {
    const { result } = withSetup(useReactivateAccount);
    expect(replace).toHaveBeenCalledWith({ query: {} });
    expect(result.confirming.value).toBe(true);

    await flushPromises();

    expect(confirmReactivation).toHaveBeenCalledWith("tok");
    expect(result.confirmed.value).toBe(true);
    expect(result.confirming.value).toBe(false);
  });

  it("después de confirmar manda al login a los 2 segundos", async () => {
    withSetup(useReactivateAccount);
    await flushPromises();

    vi.advanceTimersByTime(1999);
    expect(replace).not.toHaveBeenCalledWith({ name: "login" });

    vi.advanceTimersByTime(1);
    expect(replace).toHaveBeenCalledWith({ name: "login" });
  });

  it("si se desmonta antes, no redirige", async () => {
    const { unmount } = withSetup(useReactivateAccount);
    await flushPromises();

    unmount();
    vi.advanceTimersByTime(2000);

    expect(replace).not.toHaveBeenCalledWith({ name: "login" });
  });

  it("si la confirmación falla, el enlace es inválido", async () => {
    confirmReactivation.mockRejectedValue(axiosError(401));
    const { result } = withSetup(useReactivateAccount);

    await flushPromises();

    expect(result.invalidLink.value).toBe(true);
    expect(result.confirmed.value).toBe(false);
    expect(result.confirming.value).toBe(false);
  });
});

describe("useReactivateAccount sin token", () => {
  it("no confirma ni toca la URL", async () => {
    const { result } = withSetup(useReactivateAccount);
    await flushPromises();

    expect(confirmReactivation).not.toHaveBeenCalled();
    expect(replace).not.toHaveBeenCalled();
    expect(result.confirming.value).toBe(false);
  });

  it("pide el enlace por correo", async () => {
    const { result } = withSetup(useReactivateAccount);

    await result.requestReactivation("ana@example.com");

    expect(requestReactivation).toHaveBeenCalledWith("ana@example.com");
    expect(result.sent.value).toBe(true);
    expect(result.sending.value).toBe(false);
    expect(result.error.value).toBeNull();
  });

  it.each([
    [422, "Revisa el correo"],
    [500, "No pudimos enviar el enlace, intenta de nuevo"],
  ])("un %i al pedir el enlace da su mensaje", async (status, message) => {
    requestReactivation.mockRejectedValue(axiosError(status));
    const { result } = withSetup(useReactivateAccount);

    await result.requestReactivation("ana@example.com");

    expect(result.error.value).toBe(message);
    expect(result.sent.value).toBe(false);
  });

  it("pedir el enlace de nuevo limpia el aviso de enlace inválido", async () => {
    route.query = { token: "tok" };
    confirmReactivation.mockRejectedValue(axiosError(401));
    const { result } = withSetup(useReactivateAccount);
    await flushPromises();

    await result.requestReactivation("ana@example.com");

    expect(result.invalidLink.value).toBe(false);
  });
});
