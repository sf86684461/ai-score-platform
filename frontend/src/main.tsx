import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import 'highlight.js/styles/github.css'
import 'katex/dist/katex.min.css'
import App from './App.tsx'

// 全局错误监听，便于定位 getBoundingClientRect 等运行时错误
if (typeof window !== 'undefined') {
  window.addEventListener('error', (e) => {
    // eslint-disable-next-line no-console
    console.error('[GlobalError]', e?.message, e?.error || e);
  });
  window.addEventListener('unhandledrejection', (e) => {
    // eslint-disable-next-line no-console
    console.error('[UnhandledRejection]', e?.reason || e);
  });
}

const renderApp = () => {
  const container = document.getElementById('root');
  if (!container) {
    // 某些 WebView 环境可能出现脚本提前执行，等待 DOM 就绪后再挂载
    document.addEventListener('DOMContentLoaded', () => {
      const lateContainer = document.getElementById('root');
      if (!lateContainer) {
        // eslint-disable-next-line no-console
        console.error('[Bootstrap] root 容器未找到');
        return;
      }
      createRoot(lateContainer).render(
        <StrictMode>
          <App />
        </StrictMode>,
      );
    });
    return;
  }

  createRoot(container).render(
    <StrictMode>
      <App />
    </StrictMode>,
  );
};

renderApp();
