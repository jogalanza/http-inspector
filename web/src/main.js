import { createApp } from 'vue'
import './style.css'
import App from './App.vue'

createApp(App).mount('#app')

if (window.native) document.documentElement.classList.add('electron')
