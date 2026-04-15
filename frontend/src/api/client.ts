import axios from 'axios';

const api = axios.create({
  baseURL: '/api',
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('token');
      window.location.href = '/login';
    }
    return Promise.reject(error);
  }
);

export default api;

// Auth
export const login = (username: string, password: string) =>
  api.post('/auth/login', { username, password });

export const register = (username: string, password: string) =>
  api.post('/auth/register', { username, password });

// Documents
export interface Document {
  id: string;
  filename: string;
  content_type: string | null;
  status: string;
  error_message: string | null;
  chunk_count: number | null;
  uploaded_by: string | null;
  uploaded_at: string;
  processed_at: string | null;
}

export const getDocuments = () => api.get<Document[]>('/documents');

export const getDocument = (id: string) => api.get<Document>(`/documents/${id}`);

export const uploadDocument = (file: File) => {
  const formData = new FormData();
  formData.append('file', file);
  return api.post<Document>('/documents/upload', formData);
};

export const deleteDocument = (id: string) => api.delete(`/documents/${id}`);

export const reprocessDocument = (id: string) =>
  api.post<Document>(`/documents/${id}/reprocess`);
