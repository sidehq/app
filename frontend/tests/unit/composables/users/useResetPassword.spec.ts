import { beforeEach, describe, expect, it, vi } from "vitest";
import { useRoute, useRouter } from "vue-router";
import * as usersApi from "@/api/users";
import { useResetPassword } from "@/composables/users/useResetPassword";
import { axiosError } from "../../helpers/axiosError";

vi.mock("vue-router", () => {
  const route = { query: {} };
  const router = { replace: vi.fn() };
  return { useRoute: () => route, useRouter: () => router };
});
vi.mock("@/api/users", () => ({ confirmPasswordReset: vi.fn() }));

const route = useRoute();
const replace = vi.mocked(useRouter().replace);
const confirmPasswordReset = vi.mocked(usersApi.confirmPasswordReset);

beforeEach(() => {
  route.query = { token: "tok" };
});

describe("useResetPassword", () => {
  it("saca el token de la URL", () => {
    const { invalidLink } = useResetPassword();

    expect(replace).toHaveBeenCalledWith({ query: {} });
    expect(invalidLink.value).toBe(false);
  });

  it("sin token el enlace es inválido y no toca la URL", () => {
    route.query = {};

    const { invalidLink } = useResetPassword();

    expect(invalidLink.value).toBe(true);
    expect(replace).not.toHaveBeenCalled();
  });

  it("un token repetido en la URL cuenta como inválido", () => {
    route.query = { token: ["a", "b"] };

    const { invalidLink } = useResetPassword();

    expect(invalidLink.value).toBe(true);
    expect(replace).toHaveBeenCalledWith({ query: {} });
  });

  it("confirma con el token y las dos contraseñas", async () => {
    const { confirmReset, confirmed, sending, error } = useResetPassword();

    await confirmReset("nueva-123", "nueva-123");

    expect(confirmPasswordReset).toHaveBeenCalledWith("tok", {
      new_password: "nueva-123",
      confirm_password: "nueva-123",
    });
    expect(confirmed.value).toBe(true);
    expect(sending.value).toBe(false);
    expect(error.value).toBeNull();
  });

  it("un token vencido marca el enlace como inválido, sin mensaje de error", async () => {
    confirmPasswordReset.mockRejectedValue(
      axiosError(401, { code: "TOKEN_INVALID_OR_EXPIRED" })
    );
    const { confirmReset, invalidLink, error, confirmed } = useResetPassword();

    await confirmReset("nueva-123", "nueva-123");

    expect(invalidLink.value).toBe(true);
    expect(error.value).toBeNull();
    expect(confirmed.value).toBe(false);
  });

  it.each([
    [400, { code: "PASSWORDS_DO_NOT_MATCH" }, "Las contraseñas no coinciden"],
    [422, {}, "Revisa la contraseña"],
    [500, {}, "No pudimos cambiar la contraseña, intenta de nuevo"],
  ])("un %i con %o da su mensaje", async (status, data, message) => {
    confirmPasswordReset.mockRejectedValue(axiosError(status, data));
    const { confirmReset, error, invalidLink } = useResetPassword();

    await confirmReset("a", "b");

    expect(error.value).toBe(message);
    expect(invalidLink.value).toBe(false);
  });
});
