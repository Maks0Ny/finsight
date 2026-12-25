import type { FormEvent } from "react";
import { FormError } from "../../../shared/ui/FormError/FormError";
import { useAddMember } from "./useAddMember";
import styles from "./AddMemberForm.module.css";

type AddMemberFormProps = {
  organizationId: number;
  onAdded: (name: string) => void;
  onCancel: () => void;
};

export function AddMemberForm({ organizationId, onAdded, onCancel }: AddMemberFormProps) {
  const { add, isLoading, error } = useAddMember(organizationId);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (isLoading) return;
    const data = new FormData(event.currentTarget);
    const member = await add({
      user_id: Number(data.get("user_id")),
      role: data.get("role") === "analyst" ? "analyst" : "viewer",
    });
    if (member) onAdded(`${member.name} ${member.second_name}`);
  }

  return (
    <form className="panel padded" onSubmit={handleSubmit}>
      <div className="panel-heading">
        <div>
          <h2>Новый участник</h2>
          <p>Попросите коллегу прислать ID из профиля FinSight. Доступ откроется сразу после добавления.</p>
        </div>
      </div>
      <div className={styles.form}>
        <label className="field">ID пользователя
          <input name="user_id" type="number" min="1" max="2147483647" step="1" placeholder="Например, 24"
            required disabled={isLoading} />
        </label>
        <label className="field">Роль
          <select name="role" disabled={isLoading}>
            <option value="viewer">Наблюдатель</option>
            <option value="analyst">Аналитик</option>
          </select>
        </label>
        <div className="actions">
          <button type="submit" className="primary" disabled={isLoading}>
            {isLoading ? "Добавляем…" : "Добавить"}
          </button>
          <button type="button" className="secondary" disabled={isLoading} onClick={onCancel}>Отмена</button>
        </div>
      </div>
      <FormError message={error} />
    </form>
  );
}
