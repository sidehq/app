import { vi } from "vitest";

// Los tests de error pasan por logger.error: sin esto llenan la salida de stack traces.
vi.mock("@/utils/logger");
