import type { FormEvent } from "react";
import { Link } from "react-router";
import { FormError } from "../../../shared/ui/FormError/FormError";
import { useCreateOrganization } from "./useCreateOrganization";
import type { CreateOrganizationFormProps } from "./createOrganization.types";
import styles from "./CreateOrganizationForm.module.css";

export function CreateOrganizationForm({ onCreated }: CreateOrganizationFormProps) {
  const { create, isLoading, error, clearError } = useCreateOrganization();

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const organization = await create({
      name: String(data.get("name")),
      slug: String(data.get("slug")),
    });
    if (organization) onCreated?.(organization);
  }

  return (
    <form className={styles.form} onSubmit={handleSubmit} onChange={clearError}>
      <label className="field">
        Название организации
        <input
          name="name"
          placeholder="Например, Северный ветер"
          maxLength={200}
          autoComplete="organization"
          disabled={isLoading}
          required
        />
      </label>
      <label className="field">
        Короткий адрес
        <input
          name="slug"
          placeholder="severny-veter"
          autoComplete="off"
          autoCapitalize="none"
          spellCheck={false}
          maxLength={100}
          disabled={isLoading}
          aria-describedby="slug-hint"
          required
        />
        <small id="slug-hint">
          От 3 до 100 символов. Подойдут строчные латинские буквы, цифры и дефис между словами.
        </small>
      </label>
      <FormError message={error} />
      <div className={styles.actions}>
        <button className="primary" type="submit" disabled={isLoading}>
          {isLoading ? "Создаём…" : "Создать организацию"}
        </button>
        <Link className="secondary" to="/dashboard">Отмена</Link>
      </div>
    </form>
  );
}
