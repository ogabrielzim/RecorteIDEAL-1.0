import DougSam10DemoApp from '@/demo/DougSam10DemoApp';
import SettingsContextProvider from '@/settings/SettingsContextProvider';
import {RouterProvider, createBrowserRouter} from 'react-router-dom';

export default function App() {
  const router = createBrowserRouter([
    {
      path: '*',
      element: (
        <SettingsContextProvider>
          <DougSam10DemoApp />
        </SettingsContextProvider>
      ),
    },
  ]);

  return <RouterProvider router={router} />;
}
