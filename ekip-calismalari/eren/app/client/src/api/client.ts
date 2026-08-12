import { authApi } from './auth-api';
import { campaignsApi } from './campaigns-api';
import { productsApi } from './products-api';
import { publicApi } from './public-api';
import { serviceApi } from './service-api';
import { teamApi } from './team-api';
import { workspaceApi } from './workspace-api';

export { API_URL, ApiError, setUnauthorizedHandler } from './http-client';

export const api = {
  ...authApi,
  ...productsApi,
  ...workspaceApi,
  ...teamApi,
  ...campaignsApi,
  ...publicApi,
  ...serviceApi,
};
