// web-server.js - Claude MCP 聊天服務器（統一版本）
import express from 'express';
import { createServer } from 'http';
import cookieParser from 'cookie-parser';
import { RawMCPClient } from './raw-mcp-client.js';
import config from './config/environment.js';
import { MongooseConnectionManager } from './database/MongooseConnectionManager.js'
import redisConnectionManager from './database/RedisConnectionManager.js';
import { Logger } from './utils/logger.js';
import { createAPIRoutes } from './routes/api.js';
import { optionalAuth } from './middleware/auth.js';

// 初始化配置
const app = express();
const server = createServer(app);
const dbManager = new MongooseConnectionManager();

// 嘗試連接資料庫，失敗時繼續執行
try {
  await dbManager.connect();
  Logger.server('✅ MongoDB 連接成功');
} catch (error) {
  Logger.server('⚠️  MongoDB 連接失敗，服務將在無資料庫模式下運行');
  Logger.server(`錯誤訊息: ${error.message}`);
}

// 嘗試連接 Redis，失敗時繼續執行
if (config.redisEnabled) {
  try {
    await redisConnectionManager.connect(config.redisConfig);
    Logger.server('✅ Redis 連接成功');

    // 設置優雅關閉處理
    redisConnectionManager.setupGracefulShutdown();
  } catch (error) {
    Logger.server('⚠️  Redis 連接失敗，服務將在無 Redis 快取模式下運行');
    Logger.server(`錯誤訊息: ${error.message}`);
  }
} else {
  Logger.server('ℹ️  Redis 已停用（REDIS_ENABLED=false）');
}

app.use(express.json());
app.use(cookieParser());

// 認證中間件 - 自動解析所有請求的用戶資訊
app.use(optionalAuth);

app.use(express.static('public'));

const mcpClient = new RawMCPClient();

// 初始化 MCP
Logger.server('正在啟動 Claude MCP 服務器（原始模式）...');
await mcpClient.initialize();

// 等待工具載入
setTimeout(() => {
  const tools = mcpClient.getClaudeTools();
  Logger.server(`工具載入完成！共 ${tools.length} 個工具可用`);
}, 5000);

// PM2 IPC 監聽器：回應工具狀態查詢
if (process.send) {
  process.on('message', (packet) => {
    if (packet.data?.action === 'get_tool_status') {
      // 收集當前 worker 的工具狀態
      const mcpServers = mcpClient.mcpServers || {};
      const servers = {};

      for (const [serverName, serverConfig] of Object.entries(mcpServers)) {
        const serverConnection = mcpClient.serverConnections.get(serverName);
        const isConnected = serverConnection?.isConnected || false;

        servers[serverName] = {
          enabled: serverConfig.enabled !== false,
          connectionStatus: !serverConfig.enabled ? 'disabled' : (isConnected ? 'success' : 'error'),
          connectionError: serverConnection?.connectionError || null,
          toolCount: serverConnection?.tools?.length || 0,
          tools: serverConnection?.tools?.map(t => t.name) || []
        };
      }

      const status = {
        totalServers: Object.keys(mcpServers).length,
        connectedServers: Object.values(servers).filter(s => s.connectionStatus === 'success').length,
        totalTools: Object.values(servers).reduce((sum, s) => sum + s.toolCount, 0),
        servers
      };

      // 回應給 PM2
      process.send({
        type: 'process:msg',
        data: {
          action: 'tool_status_response',
          status,
          requestId: packet.data.requestId
        }
      });

      Logger.debug(`Worker ${process.env.pm_id} 回應工具狀態查詢: ${status.totalTools} 個工具`);
    }
  });
}

// 設定 REST API 路由
app.use('/api', createAPIRoutes(mcpClient));

// 靜態 HTML 頁面
app.get('/', (req, res) => {
  res.sendFile('index.html', { root: 'public' });
});

// 完整版頁面路由
app.get('/full', (req, res) => {
  res.sendFile('index_long.html', { root: 'public' });
});

const PORT = config.port;
server.listen(PORT, () => {
  Logger.server(`服務器運行在 http://localhost:${PORT}`);
});

// 優雅關閉
process.on('SIGINT', async () => {
  Logger.server('正在關閉服務器...');

  // 關閉 MCP 客戶端
  await mcpClient.cleanup();

  // 關閉 Redis 連接
  if (config.redisEnabled && redisConnectionManager.isReady()) {
    Logger.server('正在關閉 Redis 連接...');
    await redisConnectionManager.disconnect();
  }

  // 關閉 MongoDB 連接
  if (dbManager) {
    Logger.server('正在關閉 MongoDB 連接...');
    await dbManager.disconnect();
  }

  Logger.server('✅ 所有連接已關閉');
  process.exit(0);
});
