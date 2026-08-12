import { ANALYSIS_TIMEOUT_MS, request, UPLOAD_TIMEOUT_MS } from './http-client';
import {
  createIdempotencyScope,
  idempotentMutation,
  mutationOperation,
} from './idempotency';
import type { Appointment, AppointmentSuggestion, Customer, CustomerPayload, DashboardSummary, DashboardToday, Estimation, ImageAssessment, Quotation, QuotationUpdatePayload, RequestImage, ServiceCatalogItem, ServiceCatalogPayload, ServiceRequest, ServiceRequestPayload, ServiceRequestStatus, StatusHistory, WorkOrder, WorkOrderUpdatePayload, CustomerProfile, CustomerProfileUpdate, CustomerServiceRequestPayload, ActiveBusiness } from './types';

const customerMutationScope = createIdempotencyScope<Customer>();
const requestMutationScope = createIdempotencyScope<ServiceRequest>();
const estimationMutationScope = createIdempotencyScope<Estimation>();
const quotationMutationScope = createIdempotencyScope<Quotation>();

export const serviceApi = {
  dashboardSummary(token: string, workspaceId: string) {
    return request<DashboardSummary>(
      '/api/v1/dashboard/summary',
      {},
      { token, workspaceId },
    );
  },

  dashboardToday(token: string, workspaceId: string, limit = 5) {
    const query = new URLSearchParams({ limit: String(limit) });
    return request<DashboardToday>(
      `/api/v1/dashboard/today?${query}`,
      {},
      { token, workspaceId },
    );
  },

  dashboardRecentRequests(token: string, workspaceId: string, limit = 5) {
    const query = new URLSearchParams({ limit: String(limit) });
    return request<ServiceRequest[]>(
      `/api/v1/dashboard/recent-requests?${query}`,
      {},
      { token, workspaceId },
    );
  },

  resolveServiceRequestToken(token: string, workspaceId: string, publicToken: string): Promise<{ request_id: string }> {
    return request<{ request_id: string }>(`/api/v1/workspaces/${workspaceId}/requests/resolve`, { method: 'POST', body: JSON.stringify({ token: publicToken }) }, { token, workspaceId });
  },
  customerProfile(token: string): Promise<CustomerProfile> {
    return request<CustomerProfile>('/api/v1/customers/me/profile', { method: 'GET' }, { token });
  },
  updateCustomerProfile(token: string, payload: CustomerProfileUpdate): Promise<CustomerProfile> { return request<CustomerProfile>('/api/v1/customers/me/profile', { method: 'PUT', body: JSON.stringify(payload) }, { token }); },
  customerServiceRequests(token: string): Promise<ServiceRequest[]> { return request<ServiceRequest[]>('/api/v1/customers/me/requests', { method: 'GET' }, { token }); },
  createCustomerServiceRequest(token: string, payload: CustomerServiceRequestPayload): Promise<ServiceRequest> { return request<ServiceRequest>('/api/v1/customers/me/requests', { method: 'POST', body: JSON.stringify(payload) }, { token }); },
  cancelCustomerServiceRequest(token: string, requestId: string): Promise<ServiceRequest> { return request<ServiceRequest>('/api/v1/customers/me/requests/' + requestId + '/cancel', { method: 'POST' }, { token }); },
  activeBusinesses(token: string): Promise<ActiveBusiness[]> { return request<ActiveBusiness[]>('/api/v1/customers/businesses/active', { method: 'GET' }, { token }); },
  poolRequests(token: string, workspaceId: string): Promise<ServiceRequest[]> { return request<ServiceRequest[]>('/api/v1/workspaces/' + workspaceId + '/pool', { method: 'GET' }, { token, workspaceId }); },
  claimPoolRequest(token: string, workspaceId: string, requestId: string): Promise<ServiceRequest> { return request<ServiceRequest>('/api/v1/workspaces/' + workspaceId + '/pool/' + requestId + '/claim', { method: 'POST' }, { token, workspaceId }); },

  customers(token: string, workspaceId: string, limit = 50, offset = 0) {
    const query = new URLSearchParams({ limit: String(limit), offset: String(offset) });
    return request<Customer[]>(`/api/v1/customers?${query}`, {}, { token, workspaceId });
  },

  createCustomer(
    token: string,
    actorId: string,
    workspaceId: string,
    payload: CustomerPayload,
  ) {
    const operation = mutationOperation('customer', actorId, workspaceId, payload);
    return idempotentMutation(operation, customerMutationScope, (idempotencyKey) =>
      request<Customer>(
        '/api/v1/customers',
        {
          method: 'POST',
          headers: { 'Idempotency-Key': idempotencyKey },
          body: JSON.stringify(payload),
        },
        { token, workspaceId },
      ));
  },

  serviceRequests(token: string, workspaceId: string, limit = 50, offset = 0) {
    const query = new URLSearchParams({ limit: String(limit), offset: String(offset) });
    return request<ServiceRequest[]>(
      `/api/v1/service-requests?${query}`,
      {},
      { token, workspaceId },
    );
  },

  serviceRequest(token: string, workspaceId: string, requestId: string) {
    return request<ServiceRequest>(
      `/api/v1/service-requests/${encodeURIComponent(requestId)}`,
      {},
      { token, workspaceId },
    );
  },

  createServiceRequest(
    token: string,
    actorId: string,
    workspaceId: string,
    payload: ServiceRequestPayload,
  ) {
    const operation = mutationOperation('service-request', actorId, workspaceId, payload);
    return idempotentMutation(operation, requestMutationScope, (idempotencyKey) =>
      request<ServiceRequest>(
        '/api/v1/service-requests',
        {
          method: 'POST',
          headers: { 'Idempotency-Key': idempotencyKey },
          body: JSON.stringify(payload),
        },
        { token, workspaceId },
      ));
  },

  requestImages(token: string, workspaceId: string, requestId: string) {
    return request<RequestImage[]>(
      `/api/v1/service-requests/${encodeURIComponent(requestId)}/images`,
      {},
      { token, workspaceId },
    );
  },

  uploadRequestImage(
    token: string,
    workspaceId: string,
    requestId: string,
    body: FormData,
  ) {
    return request<RequestImage>(
      `/api/v1/service-requests/${encodeURIComponent(requestId)}/images`,
      { method: 'POST', body },
      { token, workspaceId },
      UPLOAD_TIMEOUT_MS,
    );
  },

  removeCurrentRequestImage(token: string, workspaceId: string, requestId: string) {
    return request<null>(
      `/api/v1/service-requests/${encodeURIComponent(requestId)}/images/current`,
      { method: 'DELETE' },
      { token, workspaceId },
    );
  },

  imageAssessments(token: string, workspaceId: string, requestId: string) {
    return request<ImageAssessment[]>(
      `/api/v1/service-requests/${encodeURIComponent(requestId)}/image-assessments`,
      {},
      { token, workspaceId },
    );
  },

  assessRequestImage(
    token: string,
    workspaceId: string,
    requestId: string,
    imageId: string,
    analysisMode: 'fast' | 'detailed',
  ) {
    return request<ImageAssessment>(
      `/api/v1/service-requests/${encodeURIComponent(requestId)}/images/${encodeURIComponent(imageId)}/assessments`,
      { method: 'POST', body: JSON.stringify({ analysis_mode: analysisMode }) },
      { token, workspaceId },
      ANALYSIS_TIMEOUT_MS,
    );
  },

  serviceCatalog(token: string, workspaceId: string, includeInactive = false) {
    const query = includeInactive ? '?include_inactive=true' : '';
    return request<ServiceCatalogItem[]>(
      `/api/v1/service-catalog${query}`,
      {},
      { token, workspaceId },
    );
  },

  seedServiceCatalog(token: string, workspaceId: string) {
    return request<ServiceCatalogItem[]>(
      '/api/v1/service-catalog/seed-defaults',
      { method: 'POST' },
      { token, workspaceId },
    );
  },

  createServiceCatalogItem(
    token: string,
    workspaceId: string,
    payload: ServiceCatalogPayload,
  ) {
    return request<ServiceCatalogItem>(
      '/api/v1/service-catalog',
      { method: 'POST', body: JSON.stringify(payload) },
      { token, workspaceId },
    );
  },

  updateServiceCatalogItem(
    token: string,
    workspaceId: string,
    itemId: string,
    payload: Partial<ServiceCatalogPayload>,
  ) {
    return request<ServiceCatalogItem>(
      `/api/v1/service-catalog/${encodeURIComponent(itemId)}`,
      { method: 'PATCH', body: JSON.stringify(payload) },
      { token, workspaceId },
    );
  },

  removeServiceCatalogItem(token: string, workspaceId: string, itemId: string) {
    return request<null>(
      `/api/v1/service-catalog/${encodeURIComponent(itemId)}`,
      { method: 'DELETE' },
      { token, workspaceId },
    );
  },

  analyzeServiceRequest(
    token: string,
    actorId: string,
    workspaceId: string,
    requestId: string,
  ) {
    const payload = { requestId };
    const operation = mutationOperation('service-estimation', actorId, workspaceId, payload);
    return idempotentMutation(operation, estimationMutationScope, (idempotencyKey) =>
      request<Estimation>(
        `/api/v1/service-requests/${encodeURIComponent(requestId)}/analyze`,
        { method: 'POST', headers: { 'Idempotency-Key': idempotencyKey } },
        { token, workspaceId },
        ANALYSIS_TIMEOUT_MS,
      ));
  },

  estimations(token: string, workspaceId: string, requestId: string) {
    return request<Estimation[]>(
      `/api/v1/service-requests/${encodeURIComponent(requestId)}/estimations`,
      {},
      { token, workspaceId },
    );
  },

  createQuotation(
    token: string,
    actorId: string,
    workspaceId: string,
    requestId: string,
    estimationId: string,
  ) {
    const payload = { requestId, estimationId };
    const operation = mutationOperation('service-quotation', actorId, workspaceId, payload);
    return idempotentMutation(operation, quotationMutationScope, (idempotencyKey) =>
      request<Quotation>(
        `/api/v1/service-requests/${encodeURIComponent(requestId)}/quotations`,
        {
          method: 'POST',
          headers: { 'Idempotency-Key': idempotencyKey },
          body: JSON.stringify({ estimation_id: estimationId }),
        },
        { token, workspaceId },
      ));
  },

  quotations(token: string, workspaceId: string, requestId: string) {
    return request<Quotation[]>(
      `/api/v1/service-requests/${encodeURIComponent(requestId)}/quotations`,
      {},
      { token, workspaceId },
    );
  },

  updateQuotation(
    token: string,
    workspaceId: string,
    quotationId: string,
    payload: QuotationUpdatePayload,
  ) {
    return request<Quotation>(
      `/api/v1/quotations/${encodeURIComponent(quotationId)}`,
      { method: 'PATCH', body: JSON.stringify(payload) },
      { token, workspaceId },
    );
  },

  updateServiceRequestStatus(
    token: string,
    workspaceId: string,
    requestId: string,
    status: ServiceRequestStatus,
    note?: string,
  ) {
    return request<ServiceRequest>(
      `/api/v1/service-requests/${encodeURIComponent(requestId)}/status`,
      { method: 'PATCH', body: JSON.stringify({ status, note }) },
      { token, workspaceId },
    );
  },

  statusHistory(token: string, workspaceId: string, requestId: string) {
    return request<StatusHistory[]>(
      `/api/v1/service-requests/${encodeURIComponent(requestId)}/status-history`,
      {},
      { token, workspaceId },
    );
  },

  appointmentSuggestions(
    token: string,
    workspaceId: string,
    serviceRequestId: string,
    assignedUserId?: string,
  ) {
    return request<AppointmentSuggestion[]>(
      '/api/v1/appointments/suggestions',
      {
        method: 'POST',
        body: JSON.stringify({
          service_request_id: serviceRequestId,
          assigned_user_id: assignedUserId,
        }),
      },
      { token, workspaceId },
    );
  },

  createAppointment(
    token: string,
    workspaceId: string,
    serviceRequestId: string,
    suggestion: AppointmentSuggestion,
  ) {
    return request<Appointment>(
      '/api/v1/appointments',
      {
        method: 'POST',
        body: JSON.stringify({
          service_request_id: serviceRequestId,
          assigned_user_id: suggestion.assigned_user_id,
          starts_at: suggestion.starts_at,
        }),
      },
      { token, workspaceId },
    );
  },

  appointments(token: string, workspaceId: string, upcomingOnly = false) {
    const query = upcomingOnly ? '?upcoming_only=true' : '';
    return request<Appointment[]>(
      `/api/v1/appointments${query}`,
      {},
      { token, workspaceId },
    );
  },

  workOrders(token: string, workspaceId: string) {
    return request<WorkOrder[]>('/api/v1/work-orders', {}, { token, workspaceId });
  },

  updateWorkOrder(
    token: string,
    workspaceId: string,
    workOrderId: string,
    payload: WorkOrderUpdatePayload,
  ) {
    return request<WorkOrder>(
      `/api/v1/work-orders/${encodeURIComponent(workOrderId)}`,
      { method: 'PATCH', body: JSON.stringify(payload) },
      { token, workspaceId },
    );
  },
};
