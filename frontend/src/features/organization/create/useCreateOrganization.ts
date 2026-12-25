import { useState } from "react";
import { createOrganization } from "./createOrganization.api";
import { getOrganizationCreateError } from "./createOrganization.errors";
import type { CreateOrganizationFormValues } from "./createOrganization.types";
import { validateCreateOrganization } from "./createOrganization.validation";

export function useCreateOrganization() {
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");

  async function create(values: CreateOrganizationFormValues) {
    const validationError = validateCreateOrganization(values);
    setError(validationError);
    if (validationError || isLoading) return null;

    setIsLoading(true);
    try {
      return await createOrganization({
        name: values.name.trim(),
        slug: values.slug.trim(),
        base_currency: "RUB",
        timezone: "Europe/Moscow",
        language: "ru",
      });
    } catch (requestError) {
      setError(getOrganizationCreateError(requestError));
      return null;
    } finally {
      setIsLoading(false);
    }
  }

  return { create, isLoading, error, clearError: () => setError("") };
}
