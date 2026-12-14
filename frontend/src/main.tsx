import React from 'react';
import ReactDOM from 'react-dom/client';
import App from './App';
import ActivityBar from './components/ActivityBar';
import HistoricalReplay from './components/HistoricalReplay';
import './index.css';
import ResearchDesk from './components/ResearchDesk';

const path = window.location.pathname.replace(/\/$/, '');
const Page = path === '/desk' ? ResearchDesk : path === '/history' ? HistoricalReplay : App;

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <ActivityBar liveDesk={path === '/desk'}>
      <Page />
    </ActivityBar>
  </React.StrictMode>,
);
