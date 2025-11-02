import React from 'react';
import { Alert } from 'antd';

type Props = {
  children: React.ReactNode;
};

type State = {
  hasError: boolean;
  error?: any;
  info?: React.ErrorInfo;
};

export default class ErrorBoundary extends React.Component<Props, State> {
  constructor(props: Props) {
    super(props);
    this.state = { hasError: false };
  }

  static getDerivedStateFromError(error: any) {
    return { hasError: true, error };
  }

  componentDidCatch(error: any, info: React.ErrorInfo) {
    // 在控制台详细输出，便于定位 getBoundingClientRect 报错来源
    // 包括 componentStack（组件栈）可以指向具体文件与行号
    // eslint-disable-next-line no-console
    console.error('[ErrorBoundary] Caught error:', error);
    // eslint-disable-next-line no-console
    console.error('[ErrorBoundary] Component stack:', info?.componentStack);
    this.setState({ info });
  }

  render() {
    if (this.state.hasError) {
      const stack = this.state?.error?.stack || '';
      const componentStack = this.state?.info?.componentStack || '';
      return (
        <div style={{ padding: 16 }}>
          <Alert
            type="error"
            message="页面出现错误"
            description={
              <div style={{ whiteSpace: 'pre-wrap' }}>
                {String(this.state.error)}
                {'\n\n'}堆栈：\n{stack}
                {'\n'}组件栈：\n{componentStack}
                {'\n\n'}请将以上信息发给我们以便快速定位（例如某处对 getBoundingClientRect 在空节点上的调用）。
              </div>
            }
            showIcon
          />
        </div>
      );
    }
    return this.props.children as any;
  }
}