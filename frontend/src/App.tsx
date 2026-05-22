import React, { useState, useEffect, useRef } from 'react';
import axios from 'axios';
import { 
  Activity, Server, Cpu, Wrench, Send, 
  Bot, User, GitCommit, CheckCircle2, 
  Loader2, AlertCircle
} from 'lucide-react';
import './index.css';

const API_BASE = 'http://localhost:8000/api';

interface Health {
  status: string;
  version: string;
}

interface Tool {
  name: string;
  description: string;
  source: string;
}

interface TaskResult {
  id: string;
  status: string;
  result: string;
  current_node?: string;
  next_nodes?: string[];
}

interface ChatMessage {
  id: string;
  role: 'user' | 'agent';
  content: string;
  taskId?: string;
  taskData?: TaskResult;
}

const NODES = ['planner', 'router', 'team_dispatcher', 'subagent_executor', 'synthesis', 'END'];

function App() {
  const [health, setHealth] = useState<Health | null>(null);
  const [tools, setTools] = useState<Tool[]>([]);
  const [input, setInput] = useState('');
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [isSubmitting, setIsSubmitting] = useState(false);
  
  const activeTaskRef = useRef<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  // Fetch initial system state
  useEffect(() => {
    const fetchSystem = async () => {
      try {
        const [healthRes, toolsRes] = await Promise.all([
          axios.get(`${API_BASE}/health`),
          axios.get(`${API_BASE}/tools`)
        ]);
        setHealth(healthRes.data.data);
        setTools(toolsRes.data.data.tools || []);
      } catch (e) {
        console.error("System init failed", e);
      }
    };
    fetchSystem();
  }, []);

  // Auto-scroll chat
  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  // Polling for active task
  useEffect(() => {
    let interval: number;
    if (activeTaskRef.current) {
      interval = window.setInterval(async () => {
        try {
          const taskId = activeTaskRef.current;
          if (!taskId) return;
          
          const res = await axios.get(`${API_BASE}/tasks/${taskId}`);
          const taskData: TaskResult = res.data.data;
          
          setMessages(prev => prev.map(msg => 
            msg.taskId === taskId ? { ...msg, taskData } : msg
          ));

          if (taskData.status === 'completed' || taskData.status === 'error') {
            activeTaskRef.current = null;
            setIsSubmitting(false);
            window.clearInterval(interval);
          }
        } catch (e) {
          console.error("Task polling failed", e);
        }
      }, 1000);
    }
    return () => window.clearInterval(interval);
  }, [activeTaskRef.current]);

  const handleSubmit = async () => {
    if (!input.trim() || isSubmitting) return;

    const userMsg: ChatMessage = {
      id: Date.now().toString(),
      role: 'user',
      content: input.trim()
    };
    
    setMessages(prev => [...prev, userMsg]);
    setInput('');
    setIsSubmitting(true);

    try {
      const res = await axios.post(`${API_BASE}/tasks`, { task_description: userMsg.content });
      const taskId = res.data.data.task_id;
      
      const agentMsg: ChatMessage = {
        id: (Date.now() + 1).toString(),
        role: 'agent',
        content: '',
        taskId: taskId,
        taskData: { id: taskId, status: 'running', result: 'Initializing agents...', current_node: 'START' }
      };
      
      setMessages(prev => [...prev, agentMsg]);
      activeTaskRef.current = taskId;
    } catch (e) {
      console.error(e);
      setMessages(prev => [...prev, {
        id: Date.now().toString(),
        role: 'agent',
        content: 'System Error: Failed to submit task to orchestration engine.'
      }]);
      setIsSubmitting(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit();
    }
  };

  const renderNodeTracker = (taskData: TaskResult) => {
    const currentNode = taskData.current_node || '';
    const isCompleted = taskData.status === 'completed';
    const isError = taskData.status === 'error';

    // Find index to color previous nodes green
    const currentIndex = NODES.indexOf(currentNode);

    return (
      <div className="glass-panel" style={{ padding: '16px', marginTop: '16px' }}>
        <h4 style={{ margin: '0 0 12px 0', fontSize: '0.9rem', color: 'var(--text-secondary)', display: 'flex', alignItems: 'center', gap: '6px' }}>
          <Activity size={16} /> Orchestration Trace
        </h4>
        <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '4px' }}>
          {NODES.map((node, i) => {
            const isActive = node === currentNode && !isCompleted && !isError;
            const isPast = i < currentIndex || isCompleted;
            
            let className = "node-pill";
            if (isActive) className += " active animate-pulse";
            if (isPast) className += " completed";
            
            return (
              <React.Fragment key={node}>
                <div className={className}>
                  {isActive && <Loader2 size={12} className="animate-spin" style={{ marginRight: '6px' }} />}
                  {isPast && <CheckCircle2 size={12} style={{ marginRight: '6px' }} />}
                  {node}
                </div>
                {i < NODES.length - 1 && (
                  <div className={`node-line ${isPast ? 'active' : ''}`} />
                )}
              </React.Fragment>
            );
          })}
        </div>
        
        {isError && (
          <div style={{ marginTop: '12px', color: 'var(--error)', display: 'flex', alignItems: 'center', gap: '6px', fontSize: '0.9rem' }}>
            <AlertCircle size={16} /> Pipeline Error: Execution Halted
          </div>
        )}
      </div>
    );
  };

  return (
    <div className="app-container">
      
      {/* SIDEBAR */}
      <aside className="sidebar">
        <div className="glass-panel" style={{ padding: '24px', flexShrink: 0 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '24px' }}>
            <div style={{ background: 'var(--accent-primary)', padding: '10px', borderRadius: '12px' }}>
              <Cpu size={24} color="white" />
            </div>
            <div>
              <h2 style={{ margin: 0, fontSize: '1.2rem', fontWeight: 600 }}>NexaSight</h2>
              <p style={{ margin: 0, fontSize: '0.8rem', color: 'var(--text-secondary)' }}>DevLLMOps Console</p>
            </div>
          </div>
          
          <div style={{ marginBottom: '24px' }}>
            <h3 style={{ fontSize: '0.85rem', textTransform: 'uppercase', color: 'var(--text-secondary)', letterSpacing: '1px', marginBottom: '12px', display: 'flex', alignItems: 'center', gap: '8px' }}>
              <Server size={14} /> System Health
            </h3>
            {health ? (
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', background: 'rgba(255,255,255,0.05)', padding: '12px', borderRadius: '8px' }}>
                <span style={{ fontSize: '0.9rem' }}>Engine v{health.version}</span>
                <span style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '0.85rem', color: 'var(--success)' }}>
                  <div style={{ width: '8px', height: '8px', borderRadius: '50%', background: 'var(--success)', boxShadow: '0 0 8px var(--success)' }} />
                  {health.status.toUpperCase()}
                </span>
              </div>
            ) : (
              <div className="animate-pulse" style={{ height: '40px', background: 'rgba(255,255,255,0.05)', borderRadius: '8px' }} />
            )}
          </div>

          <div>
            <h3 style={{ fontSize: '0.85rem', textTransform: 'uppercase', color: 'var(--text-secondary)', letterSpacing: '1px', marginBottom: '12px', display: 'flex', alignItems: 'center', gap: '8px' }}>
              <Wrench size={14} /> Discovered Tools
            </h3>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
              {tools.length > 0 ? tools.map(t => (
                <div key={t.name} style={{ background: 'rgba(255,255,255,0.05)', padding: '10px 12px', borderRadius: '8px', fontSize: '0.85rem' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '4px' }}>
                    <span style={{ fontWeight: 500, color: 'var(--accent-primary-hover)' }}>{t.name}</span>
                    <span style={{ background: 'rgba(255,255,255,0.1)', padding: '2px 6px', borderRadius: '4px', fontSize: '0.7rem' }}>{t.source}</span>
                  </div>
                  <div style={{ color: 'var(--text-secondary)' }}>{t.description}</div>
                </div>
              )) : (
                <div className="animate-pulse" style={{ height: '60px', background: 'rgba(255,255,255,0.05)', borderRadius: '8px' }} />
              )}
            </div>
          </div>
        </div>
      </aside>

      {/* MAIN WORKSPACE */}
      <main className="main-workspace glass-panel" style={{ padding: '24px' }}>
        
        {/* Chat History */}
        <div className="chat-history">
          {messages.length === 0 && (
            <div style={{ height: '100%', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', color: 'var(--text-secondary)', opacity: 0.6 }}>
              <GitCommit size={64} strokeWidth={1} style={{ marginBottom: '16px' }} />
              <h2>Agent Swarm Idle</h2>
              <p>Initialize a task to spin up the orchestration graph.</p>
            </div>
          )}

          {messages.map((msg) => (
            <div key={msg.id} className={`chat-bubble animate-slide-up ${msg.role}`}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '8px', color: msg.role === 'user' ? 'var(--text-primary)' : 'var(--accent-primary-hover)', fontWeight: 600 }}>
                {msg.role === 'user' ? <User size={18} /> : <Bot size={18} />}
                {msg.role === 'user' ? 'You' : 'NexaSight Swarm'}
              </div>
              
              {/* Content */}
              {msg.content && <div style={{ whiteSpace: 'pre-wrap' }}>{msg.content}</div>}
              
              {/* Task Data (Agent only) */}
              {msg.taskData && (
                <div style={{ marginTop: msg.content ? '16px' : '0' }}>
                  {msg.taskData.status === 'running' && (
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px', color: 'var(--warning)', fontWeight: 500 }}>
                      <Loader2 size={16} className="animate-spin" /> Graph Executing...
                    </div>
                  )}
                  {msg.taskData.status === 'completed' && (
                    <div style={{ color: 'var(--success)', fontWeight: 500, marginBottom: '8px' }}>
                      ✨ Task Synthesis Completed
                    </div>
                  )}
                  
                  {msg.taskData.result && msg.taskData.status !== 'running' && (
                    <pre style={{ margin: '12px 0 0 0', fontSize: '0.9rem' }}>
                      {msg.taskData.result}
                    </pre>
                  )}
                  
                  {renderNodeTracker(msg.taskData)}
                </div>
              )}
            </div>
          ))}
          <div ref={messagesEndRef} />
        </div>

        {/* Input Area */}
        <div style={{ display: 'flex', gap: '12px', marginTop: 'auto', paddingTop: '20px', borderTop: '1px solid var(--border-color)' }}>
          <textarea
            className="glass-input"
            placeholder="Describe the objective for the Agent Swarm..."
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            disabled={isSubmitting}
            rows={2}
          />
          <button 
            className="btn-primary" 
            onClick={handleSubmit} 
            disabled={!input.trim() || isSubmitting}
            style={{ width: '120px', flexShrink: 0 }}
          >
            {isSubmitting ? <Loader2 className="animate-spin" /> : <><Send size={18} /> Send</>}
          </button>
        </div>

      </main>
    </div>
  );
}

export default App;
