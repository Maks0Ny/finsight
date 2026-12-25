import { useState } from "react";
import { useNavigate } from "react-router";
import { logoutUser } from "../../auth/logout/logout.api";
import { ApiError } from "../../../shared/api/ApiError";

export function useUserMenu() {
  const navigate = useNavigate();
  const [isOpen, setIsOpen] = useState(false);

  async function logout() {
    setIsOpen(false);
    let logoutFailed = false;
    try {
      await logoutUser();
    } catch (error) {
      logoutFailed = !(error instanceof ApiError && error.status === 401);
    }
    navigate("/login", { replace: true, state: { logoutFailed } });
  }

  return {
    isOpen,
    toggleMenu: () => setIsOpen(open => !open),
    closeMenu: () => setIsOpen(false),
    logout,
  };
}
