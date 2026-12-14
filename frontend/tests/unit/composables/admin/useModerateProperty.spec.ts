import { describe, expect, it, vi } from "vitest";
import * as adminPropertiesApi from "@/api/admin/properties";
import { useModerateProperty } from "@/composables/admin/useModerateProperty";
import { axiosError } from "../../helpers/axiosError";

vi.mock("@/api/admin/properties", () => ({
  setVerification: vi.fn(),
  setStatus: vi.fn(),
}));

const setVerification = vi.mocked(adminPropertiesApi.setVerification);
const setStatus = vi.mocked(adminPropertiesApi.setStatus);

describe("useModerateProperty", () => {
  it("con los dos cambios manda primero la verificación y después el estado", async () => {
    const { moderate, success, error, saving } = useModerateProperty();

    const applied = await moderate("p1", {
      verificationStatus: "rejected",
      rejectionReason: "Fotos de otra propiedad",
      status: "inactive",
    });

    expect(applied).toBe(true);
    expect(setVerification).toHaveBeenCalledWith(
      "p1",
      "rejected",
      "Fotos de otra propiedad"
    );
    expect(setStatus).toHaveBeenCalledWith("p1", "inactive");
    expect(setVerification.mock.invocationCallOrder[0]).toBeLessThan(
      setStatus.mock.invocationCallOrder[0]
    );
    expect(success.value).toBe("Cambios guardados");
    expect(error.value).toBeNull();
    expect(saving.value).toBe(false);
  });

  it("solo manda el request del campo que cambió", async () => {
    const { moderate } = useModerateProperty();

    await moderate("p1", { status: "active" });

    expect(setVerification).not.toHaveBeenCalled();
    expect(setStatus).toHaveBeenCalledWith("p1", "active");
  });

  it("si falla la verificación no manda el estado ni reporta cambios", async () => {
    setVerification.mockRejectedValue(axiosError(409));
    const { moderate, error, success } = useModerateProperty();

    const applied = await moderate("p1", {
      verificationStatus: "verified",
      status: "active",
    });

    expect(applied).toBe(false);
    expect(setStatus).not.toHaveBeenCalled();
    expect(error.value).toBe(
      "El cambio ya no es válido — la propiedad cambió de estado. Recarga para ver el estado actual."
    );
    expect(success.value).toBeNull();
  });

  it("si la verificación entra y el estado falla, lo dice y devuelve true para refetchear", async () => {
    setStatus.mockRejectedValue(axiosError(403));
    const { moderate, error } = useModerateProperty();

    const applied = await moderate("p1", {
      verificationStatus: "verified",
      status: "active",
    });

    expect(applied).toBe(true);
    expect(error.value).toBe(
      "Se guardó la verificación, pero el estado no cambió: No tienes permisos para moderar"
    );
  });

  it.each([
    [404, "La propiedad ya no existe"],
    [403, "No tienes permisos para moderar"],
    [422, "El backend rechazó los datos del formulario"],
    [500, "No se pudo guardar"],
  ])("traduce un %i a su mensaje", async (status, message) => {
    setStatus.mockRejectedValue(axiosError(status));
    const { moderate, error } = useModerateProperty();

    await moderate("p1", { status: "active" });

    expect(error.value).toBe(message);
  });

  it("un error que no es de axios da el mensaje genérico", async () => {
    setStatus.mockRejectedValue(new TypeError("boom"));
    const { moderate, error } = useModerateProperty();

    await moderate("p1", { status: "active" });

    expect(error.value).toBe("No se pudo guardar");
  });

  it("reset limpia los mensajes", async () => {
    const { moderate, reset, success } = useModerateProperty();
    await moderate("p1", { status: "active" });

    reset();

    expect(success.value).toBeNull();
  });
});
