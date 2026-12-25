import { useState } from "react";
import { addMember } from "./members.api";
import { getMembersError } from "./members.errors";
import type { AddMemberRequest } from "./members.types";

export function useAddMember(organizationId: number) {
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState("");

  async function add(data: AddMemberRequest) {
    if (!Number.isSafeInteger(data.user_id) || data.user_id < 1) {
      setError("Введите положительный целочисленный ID пользователя");
      return null;
    }
    setError("");
    setIsLoading(true);
    try {
      return await addMember(organizationId, data);
    } catch (requestError) {
      setError(getMembersError(requestError, true));
      return null;
    } finally {
      setIsLoading(false);
    }
  }

  return { add, isLoading, error };
}
