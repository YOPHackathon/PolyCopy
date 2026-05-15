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
      
      content = content.replace(/bg-slate-900\/50/g, 'bg-slate-50/80');
      content = content.replace(/bg-slate-900/g, 'bg-white');
      content = content.replace(/bg-slate-800/g, 'bg-slate-100');
      
      content = content.replace(/border-white\/5/g, 'border-slate-200');
      content = content.replace(/border-white\/10/g, 'border-slate-200');
      content = content.replace(/border-slate-800/g, 'border-slate-200');
      content = content.replace(/border-slate-700/g, 'border-slate-300');
      
      content = content.replace(/text-white/g, 'text-slate-900');
      content = content.replace(/text-slate-400/g, 'text-slate-600');
      content = content.replace(/text-slate-300/g, 'text-slate-700');
      
      content = content.replace(/bg-white\/5/g, 'bg-slate-100');
      content = content.replace(/hover:bg-slate-800/g, 'hover:bg-slate-100');
      
      content = content.replace(/backgroundColor: '#1e293b'/g, "backgroundColor: '#ffffff'");
      content = content.replace(/border: '1px solid rgba\\(255,255,255,0.1\\)'/g, "border: '1px solid #e2e8f0'");
      
      fs.writeFileSync(fullPath, content);
    }
  }
}

processDir('./src');
console.log('Refactor complete.');
