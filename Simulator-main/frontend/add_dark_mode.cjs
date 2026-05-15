const fs = require('fs');
const path = require('path');

function processDir(dir) {
  const files = fs.readdirSync(dir);
  for (const file of files) {
    const fullPath = path.join(dir, file);
    if (fs.statSync(fullPath).isDirectory()) {
      processDir(fullPath);
    } else if (fullPath.endsWith('.tsx') || fullPath.endsWith('.ts')) {
      let content = fs.readFileSync(fullPath, 'utf-8');
      
      // We will only replace exact classes to avoid double-replacing
      // Use regex with word boundaries where appropriate
      
      const replacements = {
        'bg-slate-50/80': 'bg-slate-50/80 dark:bg-slate-900/50',
        'bg-white': 'bg-white dark:bg-slate-900',
        'bg-slate-100': 'bg-slate-100 dark:bg-slate-800',
        'border-slate-200': 'border-slate-200 dark:border-white/10',
        'border-slate-300': 'border-slate-300 dark:border-slate-700',
        'text-slate-900': 'text-slate-900 dark:text-white',
        'text-slate-600': 'text-slate-600 dark:text-slate-400',
        'text-slate-700': 'text-slate-700 dark:text-slate-300',
        'hover:bg-slate-100': 'hover:bg-slate-100 dark:hover:bg-slate-800'
      };

      for (const [light, darkStr] of Object.entries(replacements)) {
        // Find the light class that doesn't already have the dark class next to it
        // and isn't part of another string.
        const regex = new RegExp(`(?<!dark:)\\b${light.replace(/\//g, '\\/')}\\b(?!\\s+dark:)`, 'g');
        content = content.replace(regex, darkStr);
      }
      
      fs.writeFileSync(fullPath, content);
    }
  }
}

processDir('./src');
console.log('Added dark mode classes.');
