import { describe, expect, it, vi } from "vitest";
import * as usersApi from "@/api/users";
import { useChangePassword } from "@/composables/users/useChangePassword";
import { axiosError } from "../../helpers/axiosError";

const authStore = vi.hoisted(() => ({ logout: vi.fn() }));

vi.mock("@/api/users", () => ({ changePassword: vi.fn() }));
vi.mock("@/stores/auth", () => ({ useAuthStore: () => authStore }));

const changePasswordApi = vi.mocked(usersApi.changePassword);

describe("useChangePassword", () => {
  it("cambia la contraseña y manda al login", async () => {
    const { changePassword, error, sending } = useChangePassword();

    await changePassword("vieja", "nueva");

    expect(changePasswordApi).toHaveBeenCalledWith({
      old_password: "vieja",
      new_password: "nueva",
    });
    expect(authStore.logout).toHaveBeenCalledWith({ name: "login" });
    expect(error.value).toBeNull();
    expect(sending.value).toBe(false);
  });

  it.each([
    [
      401,
      { code: "INVALID_CREDENTIALS" },
      "La contraseña actual es incorrecta",
    ],
    [
      400,
      { code: "PASSWORD_SAME_AS_OLD" },
      "La nueva contraseña debe ser distinta a la actual",
    ],
    [422, {}, "Revisa la contraseña"],
    [500, {}, "Error al actualizar la contraseña"],
  ])(
    "un %i con %o da su mensaje y no cierra sesión",
    async (status, data, message) => {
      changePasswordApi.mockRejectedValue(axiosError(status, data));
      const { changePassword, error } = useChangePassword();

      await changePassword("vieja", "nueva");

      expect(error.value).toBe(message);
      expect(authStore.logout).not.toHaveBeenCalled();
    }
  );
});
