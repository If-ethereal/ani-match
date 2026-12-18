import { readFileSync } from 'node:fs'

export default {
  // 仅打包项目自有的静态文件，本地图片由 Flask 单独提供。
  build: { copyPublicDir: false },
  plugins: [{
    name: 'animatch-static-assets',
    generateBundle() {
      for (const fileName of ['logo.svg', 'summer.png', '番遇.html']) {
        this.emitFile({ type: 'asset', fileName, source: readFileSync('public/' + fileName) })
      }
    },
  }],
  server: {
    proxy: { '/api': 'http://127.0.0.1:5180' },
  },
}
