import axios from "axios";
import { API } from "@/config";
import { applyAuthInterceptor } from "@/api/clients/interceptors";

const avmClient = axios.create({
  baseURL: API.AVM_BASE_URL,
  timeout: 8000,
  withCredentials: true,
});

applyAuthInterceptor(avmClient);

export default avmClient;
