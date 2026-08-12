/**
 * MoeFront API Client
 * Consumes the external Django REST API.
 */

const API_BASE = import.meta.env.PUBLIC_API_URL || 'http://localhost:8000';
const API_TIMEOUT_MS = 10000;

/**
 * Generic fetch wrapper with timeout and consistent error format.
 * @param {string} endpoint - API endpoint path (e.g. '/api/messages/')
 * @param {Object} options - fetch options + optional `operation` label for errors
 * @returns {Promise<any>} parsed JSON response
 */
async function apiFetch(endpoint, options = {}) {
  const { operation = 'Request', headers: customHeaders, ...rest } = options;

  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), API_TIMEOUT_MS);

  try {
    const url = `${API_BASE}${endpoint}`;
    const res = await fetch(url, {
      ...rest,
      signal: controller.signal,
      headers: {
        'Content-Type': 'application/json',
        ...customHeaders,
      },
    });

    if (!res.ok) {
      throw new Error(`${operation} failed: ${res.status}`);
    }

    return res.json();
  } catch (err) {
    if (err.name === 'AbortError') {
      throw new Error(`${operation} failed: timeout`);
    }
    throw err;
  } finally {
    clearTimeout(timeoutId);
  }
}

/**
 * Fetch messages from the API.
 * @param {number} [page=1] - page number
 * @returns {Promise<Array|Object>} list of messages or paginated response
 */
export async function getMessages(page = 1) {
  return apiFetch(`/api/messages/?page=${page}`, { operation: 'Messages fetch' });
}

/**
 * Fetch posters from the API.
 * @param {number} [page=1] - page number
 * @returns {Promise<Array|Object>} list of posters or paginated response
 */
export async function getPosters(page = 1) {
  return apiFetch(`/api/posters/?page=${page}`, { operation: 'Posters fetch' });
}

/**
 * Submit a join application.
 * @param {Object} data - form data
 * @returns {Promise<Object>} response
 */
export async function submitJoin(data) {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), API_TIMEOUT_MS);

  try {
    const url = `${API_BASE}/api/applicants/`;
    const res = await fetch(url, {
      method: 'POST',
      signal: controller.signal,
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    });

    if (!res.ok) {
      const errorData = await res.json().catch(() => ({}));
      throw new Error(errorData.detail || `Join submission failed: ${res.status}`);
    }

    return res.json();
  } catch (err) {
    if (err.name === 'AbortError') {
      throw new Error('Join submission failed: timeout');
    }
    throw err;
  } finally {
    clearTimeout(timeoutId);
  }
}

export { API_BASE };
