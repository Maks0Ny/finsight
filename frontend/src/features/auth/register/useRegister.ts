import { useState } from "react";

import { ApiError } from "../../../shared/api/ApiError";
import { registerUser } from "./register.api";
import { REGISTER_ERRORS } from "./register.errors";
import type { RegisterRequest } from "./register.types";

export function useRegister() {
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");

  async function register(data: RegisterRequest) {
    setIsLoading(true);
    setError("");

    try {
      return await registerUser(data);
    } catch (requestError) {
      if (requestError instanceof ApiError && requestError.status === 409) {
        setError(REGISTER_ERRORS.emailExists);
      } else if (requestError instanceof ApiError && requestError.status === 422) {
        setError(REGISTER_ERRORS.invalidData);
      } else if (requestError instanceof TypeError || (requestError instanceof ApiError && requestError.status >= 500)) {
        setError(REGISTER_ERRORS.serverUnavailable);
      } else {
        setError(REGISTER_ERRORS.unknown);
      }
      return null;
    } finally {
      setIsLoading(false);
    }
  }

  return {
    register,
    isLoading,
    error,
  };
}
