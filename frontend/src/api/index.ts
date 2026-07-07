/**
 * Axios 实例配置
 * 统一配置请求拦截器、响应拦截器、超时、错误处理
 */
import axios from 'axios';

// 创建 Axios 实例，baseURL 使用相对路径（由 Vite 代理到后端）
const apiClient = axios.create({
  baseURL: '/api',
  timeout: 60000, // 分析任务可能耗时较长，设置 60 秒超时
  headers: {
    'Content-Type': 'application/json',
  },
});

/**
 * 请求拦截器
 * 可在此添加 token、自定义 header 等
 */
apiClient.interceptors.request.use(
  (config) => {
    // 如需添加认证 token，在此处处理
    // const token = localStorage.getItem('token');
    // if (token) config.headers.Authorization = `Bearer ${token}`;
    return config;
  },
  (error) => {
    return Promise.reject(error);
  }
);

/**
 * 响应拦截器
 * 统一处理错误，提取数据
 */
apiClient.interceptors.response.use(
  (response) => {
    return response.data;
  },
  (error) => {
    // 统一错误处理
    if (error.code === 'ECONNABORTED') {
      console.error('请求超时，请稍后重试');
    } else if (error.response) {
      const status = error.response.status;
      switch (status) {
        case 400:
          console.error('请求参数错误');
          break;
        case 401:
          console.error('未授权，请重新登录');
          break;
        case 403:
          console.error('拒绝访问');
          break;
        case 404:
          console.error('请求资源不存在');
          break;
        case 500:
          console.error('服务器内部错误');
          break;
        default:
          console.error(`请求失败: ${status}`);
      }
    } else {
      console.error('网络错误，请检查网络连接');
    }
    return Promise.reject(error);
  }
);

export default apiClient;
