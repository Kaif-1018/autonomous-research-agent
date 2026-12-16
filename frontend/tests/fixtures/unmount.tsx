import { createRoot } from 'react-dom/client'
import App from '../../src/App'

const root = createRoot(document.getElementById('root')!)
root.render(<App />)
document.getElementById('unmount')!.addEventListener('click', () => root.unmount())
