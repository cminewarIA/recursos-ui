import React from 'react';
import { createRoot } from 'react-dom/client';
import App from './App.tsx';
import { I18nProvider } from './i18n';
import { ThemeCatalogProvider } from './themes';
import './index.css';

interface RootErrorBoundaryState {
  hasError: boolean;
  message: string;
}

class RootErrorBoundary extends React.Component<{ children: React.ReactNode }, RootErrorBoundaryState> {
  state: RootErrorBoundaryState = { hasError: false, message: '' };

  static getDerivedStateFromError(error: Error): RootErrorBoundaryState {
    return { hasError: true, message: error?.message || 'Error inesperado en la interfaz' };
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="flex min-h-screen items-center justify-center bg-[#F5F4F2] p-6 text-[#0F1F10] dark:bg-[#0A140B] dark:text-[#F5F4F2]">
          <div className="max-w-md rounded-2xl border border-black/10 bg-white p-6 text-center shadow-lg dark:border-white/10 dark:bg-[#111F13]">
            <p className="text-sm font-semibold text-rose-600 dark:text-rose-400">
              {this.state.message}
            </p>
            <button
              type="button"
              onClick={() => window.location.reload()}
              className="mt-4 inline-flex items-center rounded-xl bg-[#1E6B38] px-4 py-2 text-xs font-semibold text-white dark:bg-[#C6F19D] dark:text-[#0A140B]"
            >
              Recargar panel
            </button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}

createRoot(document.getElementById('root')!).render(
  <RootErrorBoundary>
    <I18nProvider>
      <ThemeCatalogProvider>
        <App />
      </ThemeCatalogProvider>
    </I18nProvider>
  </RootErrorBoundary>
);
