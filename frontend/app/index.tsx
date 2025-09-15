import React, { useState, useEffect } from 'react';
import { 
  Text, 
  View, 
  StyleSheet, 
  TouchableOpacity, 
  ScrollView, 
  SafeAreaView,
  Dimensions,
  Alert
} from "react-native";
import { StatusBar } from 'expo-status-bar';
import { Ionicons } from '@expo/vector-icons';
import axios from 'axios';

const { width, height } = Dimensions.get('window');

const EXPO_PUBLIC_BACKEND_URL = process.env.EXPO_PUBLIC_BACKEND_URL;
const API_BASE_URL = `${EXPO_PUBLIC_BACKEND_URL}/api`;

interface VPNServer {
  id: string;
  country: string;
  city: string;
  flag: string;
  signal: number;
  premium: boolean;
  load?: number;
}

interface ConnectionSession {
  id: string;
  user_id: string;
  server_id: string;
  server_country: string;
  server_city: string;
  start_time: string;
  end_time?: string;
  duration_seconds?: number;
  data_used_mb: number;
  is_active: boolean;
}

interface ConnectionStats {
  isConnected: boolean;
  connectedServer: VPNServer | null;
  connectionTime: string;
  dataUsed: string;
  uploadSpeed: string;
  downloadSpeed: string;
  currentSession: ConnectionSession | null;
}

export default function HaloVPN() {
  const [connectionStats, setConnectionStats] = useState<ConnectionStats>({
    isConnected: false,
    connectedServer: null,
    connectionTime: '00:00:00',
    dataUsed: '0 MB',
    uploadSpeed: '0 KB/s',
    downloadSpeed: '0 KB/s',
    currentSession: null,
  });
  
  const [servers, setServers] = useState<VPNServer[]>([]);
  const [selectedServer, setSelectedServer] = useState<VPNServer | null>(null);
  const [showServerList, setShowServerList] = useState(false);
  const [connectionStartTime, setConnectionStartTime] = useState<Date | null>(null);
  const [loading, setLoading] = useState(false);

  // Load servers and active session on app start
  useEffect(() => {
    loadServers();
    checkActiveSession();
  }, []);

  const loadServers = async () => {
    try {
      const response = await axios.get(`${API_BASE_URL}/servers`);
      setServers(response.data);
    } catch (error) {
      console.error('Failed to load servers:', error);
      Alert.alert('Error', 'Failed to load VPN servers');
    }
  };

  const checkActiveSession = async () => {
    try {
      const response = await axios.get(`${API_BASE_URL}/sessions/active`);
      const activeSession = response.data;
      
      if (activeSession) {
        // Find the server for this session
        const serverResponse = await axios.get(`${API_BASE_URL}/servers`);
        const server = serverResponse.data.find((s: VPNServer) => s.id === activeSession.server_id);
        
        if (server) {
          setSelectedServer(server);
          setConnectionStats(prev => ({
            ...prev,
            isConnected: true,
            connectedServer: server,
            currentSession: activeSession,
          }));
          setConnectionStartTime(new Date(activeSession.start_time));
        }
      }
    } catch (error) {
      console.error('Failed to check active session:', error);
    }
  };

  // Timer for connection duration
  useEffect(() => {
    let interval: NodeJS.Timeout;
    
    if (connectionStats.isConnected && connectionStartTime) {
      interval = setInterval(() => {
        const now = new Date();
        const diff = now.getTime() - connectionStartTime.getTime();
        const hours = Math.floor(diff / (1000 * 60 * 60));
        const minutes = Math.floor((diff % (1000 * 60 * 60)) / (1000 * 60));
        const seconds = Math.floor((diff % (1000 * 60)) / 1000);
        
        const timeString = `${hours.toString().padStart(2, '0')}:${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}`;
        
        // Simulate data usage and speeds
        const newDataUsed = Math.floor(diff / 1000 * 0.5); // ~0.5 MB per second simulation
        const uploadSpeed = Math.floor(Math.random() * 100) + 50;
        const downloadSpeed = Math.floor(Math.random() * 200) + 100;
        
        setConnectionStats(prev => ({
          ...prev,
          connectionTime: timeString,
          dataUsed: `${newDataUsed} MB`,
          uploadSpeed: `${uploadSpeed} KB/s`,
          downloadSpeed: `${downloadSpeed} KB/s`,
        }));
        
        // Update session data in backend
        if (connectionStats.currentSession) {
          updateSessionData(connectionStats.currentSession.id, newDataUsed);
        }
      }, 1000);
    }
    
    return () => {
      if (interval) clearInterval(interval);
    };
  }, [connectionStats.isConnected, connectionStartTime]);

  const updateSessionData = async (sessionId: string, dataUsedMb: number) => {
    try {
      await axios.put(`${API_BASE_URL}/sessions/${sessionId}`, {
        data_used_mb: dataUsedMb,
      });
    } catch (error) {
      console.error('Failed to update session data:', error);
    }
  };

  const handleConnect = async () => {
    if (!selectedServer) {
      Alert.alert('Error', 'Please select a server first');
      return;
    }

    setLoading(true);

    try {
      if (connectionStats.isConnected) {
        // Disconnect
        if (connectionStats.currentSession) {
          const duration = connectionStartTime ? 
            Math.floor((new Date().getTime() - connectionStartTime.getTime()) / 1000) : 0;
          
          await axios.delete(`${API_BASE_URL}/sessions/${connectionStats.currentSession.id}`);
          
          // Show connection summary
          Alert.alert(
            'Connection Summary',
            `Server: ${selectedServer.city}, ${selectedServer.country}\nDuration: ${connectionStats.connectionTime}\nData Used: ${connectionStats.dataUsed}`,
            [{ text: 'OK' }]
          );
        }
        
        setConnectionStats(prev => ({
          ...prev,
          isConnected: false,
          connectedServer: null,
          connectionTime: '00:00:00',
          dataUsed: '0 MB',
          uploadSpeed: '0 KB/s',
          downloadSpeed: '0 KB/s',
          currentSession: null,
        }));
        setConnectionStartTime(null);
      } else {
        // Connect
        const sessionData = {
          server_id: selectedServer.id,
          server_country: selectedServer.country,
          server_city: selectedServer.city,
        };
        
        const response = await axios.post(`${API_BASE_URL}/sessions`, sessionData);
        const newSession = response.data;
        
        setConnectionStats(prev => ({
          ...prev,
          isConnected: true,
          connectedServer: selectedServer,
          currentSession: newSession,
        }));
        setConnectionStartTime(new Date());
      }
    } catch (error) {
      console.error('Connection failed:', error);
      Alert.alert('Error', 'Failed to connect to VPN server');
    } finally {
      setLoading(false);
    }
  };

  const getSignalBars = (signal: number) => {
    const bars = Math.ceil(signal / 25);
    return Array(4).fill(0).map((_, i) => (
      <View
        key={i}
        style={[
          styles.signalBar,
          { backgroundColor: i < bars ? '#4A90E2' : '#2A4A73' }
        ]}
      />
    ));
  };

  const groupServersByCountry = (servers: VPNServer[]) => {
    return servers.reduce((acc, server) => {
      if (!acc[server.country]) {
        acc[server.country] = [];
      }
      acc[server.country].push(server);
      return acc;
    }, {} as Record<string, VPNServer[]>);
  };

  const groupedServers = groupServersByCountry(servers);

  if (showServerList) {
    return (
      <SafeAreaView style={styles.container}>
        <StatusBar style="light" />
        <View style={styles.header}>
          <TouchableOpacity 
            style={styles.backButton}
            onPress={() => setShowServerList(false)}
          >
            <Ionicons name="arrow-back" size={24} color="#fff" />
          </TouchableOpacity>
          <Text style={styles.headerTitle}>Select Server</Text>
        </View>
        
        <ScrollView style={styles.serverList}>
          {Object.entries(groupedServers).map(([country, servers]) => (
            <View key={country} style={styles.countryGroup}>
              <Text style={styles.countryHeader}>{country}</Text>
              {servers.map((server) => (
                <TouchableOpacity
                  key={server.id}
                  style={[
                    styles.serverItem,
                    selectedServer?.id === server.id && styles.selectedServer
                  ]}
                  onPress={() => {
                    setSelectedServer(server);
                    setShowServerList(false);
                  }}
                >
                  <View style={styles.serverInfo}>
                    <Text style={styles.serverFlag}>{server.flag}</Text>
                    <View style={styles.serverDetails}>
                      <Text style={styles.serverCity}>{server.city}</Text>
                      <Text style={styles.serverCountry}>{server.country}</Text>
                    </View>
                  </View>
                  <View style={styles.serverStats}>
                    <View style={styles.signalContainer}>
                      {getSignalBars(server.signal)}
                    </View>
                    <Text style={styles.signalText}>{server.signal}%</Text>
                    {server.load !== undefined && (
                      <Text style={styles.loadText}>Load: {server.load}%</Text>
                    )}
                  </View>
                </TouchableOpacity>
              ))}
            </View>
          ))}
        </ScrollView>
      </SafeAreaView>
    );
  }

  return (
    <SafeAreaView style={styles.container}>
      <StatusBar style="light" />
      
      {/* Header */}
      <View style={styles.header}>
        <View style={styles.logoContainer}>
          <Ionicons name="shield-checkmark" size={32} color="#00D4FF" />
          <Text style={styles.appName}>HaloVPN</Text>
        </View>
      </View>

      {/* Connection Status */}
      <View style={styles.statusContainer}>
        <View style={[
          styles.connectionCircle,
          { backgroundColor: connectionStats.isConnected ? '#4CAF50' : '#FF5252' }
        ]}>
          <Ionicons 
            name={connectionStats.isConnected ? "shield-checkmark" : "shield-outline"} 
            size={60} 
            color="#fff" 
          />
        </View>
        
        <Text style={styles.statusText}>
          {connectionStats.isConnected ? 'Connected' : 'Disconnected'}
        </Text>
        
        {connectionStats.connectedServer && (
          <Text style={styles.serverText}>
            {connectionStats.connectedServer.flag} {connectionStats.connectedServer.city}, {connectionStats.connectedServer.country}
          </Text>
        )}
      </View>

      {/* Connection Stats */}
      {connectionStats.isConnected && (
        <View style={styles.statsContainer}>
          <View style={styles.statItem}>
            <Ionicons name="time-outline" size={20} color="#00D4FF" />
            <Text style={styles.statLabel}>Duration</Text>
            <Text style={styles.statValue}>{connectionStats.connectionTime}</Text>
          </View>
          
          <View style={styles.statItem}>
            <Ionicons name="analytics-outline" size={20} color="#00D4FF" />
            <Text style={styles.statLabel}>Data Used</Text>
            <Text style={styles.statValue}>{connectionStats.dataUsed}</Text>
          </View>
          
          <View style={styles.statRow}>
            <View style={styles.statItem}>
              <Ionicons name="arrow-up-outline" size={16} color="#4CAF50" />
              <Text style={styles.statSmallLabel}>Upload</Text>
              <Text style={styles.statSmallValue}>{connectionStats.uploadSpeed}</Text>
            </View>
            
            <View style={styles.statItem}>
              <Ionicons name="arrow-down-outline" size={16} color="#2196F3" />
              <Text style={styles.statSmallLabel}>Download</Text>
              <Text style={styles.statSmallValue}>{connectionStats.downloadSpeed}</Text>
            </View>
          </View>
        </View>
      )}

      {/* Server Selection */}
      <TouchableOpacity 
        style={styles.serverSelector}
        onPress={() => setShowServerList(true)}
      >
        <View style={styles.selectorContent}>
          <Ionicons name="server-outline" size={24} color="#00D4FF" />
          <View style={styles.selectorText}>
            <Text style={styles.selectorLabel}>Server</Text>
            <Text style={styles.selectorValue}>
              {selectedServer ? `${selectedServer.flag} ${selectedServer.city}` : 'Select Server'}
            </Text>
          </View>
        </View>
        <Ionicons name="chevron-forward" size={20} color="#666" />
      </TouchableOpacity>

      {/* Connect Button */}
      <TouchableOpacity 
        style={[
          styles.connectButton,
          { 
            backgroundColor: connectionStats.isConnected ? '#FF5252' : '#4CAF50',
            opacity: loading ? 0.7 : 1
          }
        ]}
        onPress={handleConnect}
        disabled={loading}
      >
        <Text style={styles.connectButtonText}>
          {loading ? 'Connecting...' : (connectionStats.isConnected ? 'Disconnect' : 'Connect')}
        </Text>
      </TouchableOpacity>

      {/* Footer */}
      <View style={styles.footer}>
        <Text style={styles.footerText}>© Tapas Khandual</Text>
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#0B1426', // Deep space blue
  },
  header: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: 20,
    paddingVertical: 15,
    borderBottomWidth: 1,
    borderBottomColor: '#1A2B4A',
    backgroundColor: '#0F1B2E',
  },
  backButton: {
    marginRight: 15,
  },
  headerTitle: {
    fontSize: 20,
    fontWeight: 'bold',
    color: '#E6F2FF',
  },
  logoContainer: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  appName: {
    fontSize: 24,
    fontWeight: 'bold',
    color: '#E6F2FF',
    marginLeft: 10,
  },
  statusContainer: {
    alignItems: 'center',
    paddingVertical: 40,
  },
  connectionCircle: {
    width: 140,
    height: 140,
    borderRadius: 70,
    justifyContent: 'center',
    alignItems: 'center',
    marginBottom: 20,
    shadowColor: '#4A90E2',
    shadowOffset: { width: 0, height: 0 },
    shadowOpacity: 0.6,
    shadowRadius: 20,
    elevation: 20,
  },
  statusText: {
    fontSize: 24,
    fontWeight: 'bold',
    color: '#E6F2FF',
    marginBottom: 10,
  },
  serverText: {
    fontSize: 16,
    color: '#A5C9EA',
  },
  statsContainer: {
    backgroundColor: 'rgba(26, 43, 74, 0.8)',
    marginHorizontal: 20,
    borderRadius: 15,
    padding: 20,
    marginBottom: 20,
    borderWidth: 1,
    borderColor: '#2A4A73',
    shadowColor: '#4A90E2',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.3,
    shadowRadius: 10,
    elevation: 5,
  },
  statItem: {
    alignItems: 'center',
    marginBottom: 15,
  },
  statLabel: {
    fontSize: 14,
    color: '#A5C9EA',
    marginTop: 5,
  },
  statValue: {
    fontSize: 18,
    fontWeight: 'bold',
    color: '#E6F2FF',
    marginTop: 2,
  },
  statRow: {
    flexDirection: 'row',
    justifyContent: 'space-around',
  },
  statSmallLabel: {
    fontSize: 12,
    color: '#A5C9EA',
    marginTop: 3,
  },
  statSmallValue: {
    fontSize: 14,
    fontWeight: 'bold',
    color: '#E6F2FF',
    marginTop: 1,
  },
  serverSelector: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    backgroundColor: 'rgba(26, 43, 74, 0.8)',
    marginHorizontal: 20,
    borderRadius: 15,
    padding: 20,
    marginBottom: 30,
    borderWidth: 1,
    borderColor: '#2A4A73',
    shadowColor: '#4A90E2',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.3,
    shadowRadius: 10,
    elevation: 5,
  },
  selectorContent: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  selectorText: {
    marginLeft: 15,
  },
  selectorLabel: {
    fontSize: 14,
    color: '#A5C9EA',
  },
  selectorValue: {
    fontSize: 16,
    fontWeight: 'bold',
    color: '#E6F2FF',
    marginTop: 2,
  },
  connectButton: {
    marginHorizontal: 20,
    borderRadius: 25,
    paddingVertical: 18,
    alignItems: 'center',
    marginBottom: 20,
    shadowColor: '#4A90E2',
    shadowOffset: { width: 0, height: 4 },
    shadowOpacity: 0.4,
    shadowRadius: 15,
    elevation: 8,
  },
  connectButtonText: {
    fontSize: 18,
    fontWeight: 'bold',
    color: '#FFFFFF',
  },
  footer: {
    alignItems: 'center',
    paddingBottom: 20,
  },
  footerText: {
    fontSize: 12,
    color: '#6B8BB5',
  },
  serverList: {
    flex: 1,
    backgroundColor: '#0B1426',
  },
  countryGroup: {
    marginBottom: 20,
  },
  countryHeader: {
    fontSize: 18,
    fontWeight: 'bold',
    color: '#4A90E2',
    paddingHorizontal: 20,
    paddingVertical: 15,
    backgroundColor: 'rgba(26, 43, 74, 0.9)',
    borderBottomWidth: 1,
    borderBottomColor: '#2A4A73',
  },
  serverItem: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 20,
    paddingVertical: 15,
    borderBottomWidth: 1,
    borderBottomColor: '#1A2B4A',
    backgroundColor: 'rgba(15, 27, 46, 0.8)',
  },
  selectedServer: {
    backgroundColor: 'rgba(74, 144, 226, 0.2)',
    borderLeftWidth: 4,
    borderLeftColor: '#4A90E2',
  },
  serverInfo: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  serverFlag: {
    fontSize: 24,
    marginRight: 15,
  },
  serverDetails: {},
  serverCity: {
    fontSize: 16,
    fontWeight: 'bold',
    color: '#E6F2FF',
  },
  serverCountry: {
    fontSize: 14,
    color: '#A5C9EA',
  },
  serverStats: {
    alignItems: 'center',
  },
  signalContainer: {
    flexDirection: 'row',
    marginBottom: 5,
  },
  signalBar: {
    width: 3,
    height: 12,
    marginHorizontal: 1,
    borderRadius: 1,
  },
  signalText: {
    fontSize: 12,
    color: '#A5C9EA',
  },
  loadText: {
    fontSize: 10,
    color: '#6B8BB5',
    marginTop: 2,
  },
});