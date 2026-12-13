import { AxiosError, AxiosHeaders } from "axios";

export function axiosError(status: number, data: unknown = {}): AxiosError {
  const config = { headers: new AxiosHeaders() };
  return new AxiosError(
    `Request failed with status code ${status}`,
    AxiosError.ERR_BAD_REQUEST,
    config,
    null,
    { status, statusText: "", headers: {}, config, data }
  );
}
