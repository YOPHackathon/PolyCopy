import { createBrowserRouter } from 'react-router-dom';
import { AppShell } from '../components/layout/AppShell';
import { BettorSelectionPage } from '../pages/BettorSelectionPage';
import { BettorProfilePage } from '../pages/BettorProfilePage';
import { SimulationSetupPage } from '../pages/SimulationSetupPage';
import { SimulationResultsPage } from '../pages/SimulationResultsPage';

export const router = createBrowserRouter([
  {
    path: '/',
    element: <AppShell><BettorSelectionPage /></AppShell>,
  },
  {
    path: '/profile/:id',
    element: <AppShell><BettorProfilePage /></AppShell>,
  },
  {
    path: '/setup',
    element: <AppShell><SimulationSetupPage /></AppShell>,
  },
  {
    path: '/results',
    element: <AppShell><SimulationResultsPage /></AppShell>,
  }
]);
