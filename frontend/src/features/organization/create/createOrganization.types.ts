import type {
  Organization,
} from "../../../entities/organization/organization.types";


/*
  Значения, которые пользователь вводит в форму
*/
export type CreateOrganizationFormValues = {
  name: string;
  slug: string;
};

/*
  Данные, которые отправляются на backend
*/
export type CreateOrganizationRequest = {
  name: string;
  slug: string;
  base_currency: string;
  timezone: string;
  language: string;
};

/*
  Props компонента CreateOrganizationForm.

  onCreated вызывается после успешного создания
  и передаёт созданную организацию родителю.
*/
export type CreateOrganizationFormProps = {
  onCreated?: (
    organization: Organization,
  ) => void;
};
