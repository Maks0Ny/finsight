import { useState } from "react";
import type { OrganizationMember } from "../../../entities/organization/organization.types";
import { getRequestError } from "../../../shared/api/useRequest";
import { FormError } from "../../../shared/ui/FormError/FormError";
import { changeMember } from "./members.api";
import { roleNames, type AddMemberRequest } from "./members.types";

type Props = {
  member: OrganizationMember;
  organizationId: number;
  onChanged: (text: string) => void;
};

export function MemberActions({ member, organizationId, onChanged }: Props) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const name = member.name + " " + member.second_name;

  async function update(role: AddMemberRequest["role"] | null) {
    if (!role && !window.confirm(`Закрыть доступ к организации для пользователя ${name}?`)) return;
    if (role === "analyst" && !window.confirm(`Разрешить пользователю ${name} загружать данные и скачивать отчёты?`)) return;
    setBusy(true);
    setError("");
    try {
      await changeMember(organizationId, member.user_id, role);
      onChanged(role ? `${name} · ${roleNames[role]}` : `Доступ закрыт · ${name}`);
    } catch (reason) {
      setError(getRequestError(reason));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="actions">
      <select aria-label={`Роль · ${name}`} value={member.role} disabled={busy}
        onChange={event => update(event.target.value === "viewer" ? "viewer" : "analyst")}>
        <option value="analyst">{roleNames.analyst}</option>
        <option value="viewer">{roleNames.viewer}</option>
      </select>
      <button className="text-button negative" type="button" onClick={() => update(null)} disabled={busy}>
        Исключить
      </button>
      <FormError message={error} />
    </div>
  );
}
