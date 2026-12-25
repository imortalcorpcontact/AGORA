import { FormEvent, useEffect, useState } from "react";
import { BackgroundStudio } from "./components/BackgroundStudio";
import { Capacitor } from "@capacitor/core";
import { Camera, CameraResultType, CameraSource } from "@capacitor/camera";
import { ModerationQueue } from "./components/ModerationQueue";
import { StaffPanel } from "./components/StaffPanel";
import { ReportMessageDialog } from "./components/ReportMessageDialog";
import { SupportInbox } from "./components/SupportInbox";
import { VerificationQueue } from "./components/VerificationQueue";
import { ProfileFriends, ServerFeatures, RealtimeNotifications, AccountSecurity, ChatAttachmentView } from "./components/CommunityFeatures";
import { FeatureCenter, ServerBoostControls } from "./components/FeatureCenter";
import { VoiceRoomControl } from "./components/VoiceRoomControl";
import { WorkspaceHub } from "./components/WorkspaceHub";
import { AppealCenter } from "./components/AppealCenter";
import { DevelopersPage } from "./components/DevelopersPage";
import { PublicProfile } from "./components/PublicProfile";
import { DonationPage } from "./components/DonationPage";
import { MyReports } from "./components/MyReports";


async function captureNativePhoto(): Promise<File> {
  const photo = await Camera.getPhoto({
    quality: 86,
    allowEditing: true,
    resultType: CameraResultType.Uri,
    source: CameraSource.Camera,
  });
  if (!photo.webPath) throw new Error("La photo n'a pas pu être récupérée.");
  const response = await fetch(photo.webPath);
  if (!response.ok) throw new Error("Impossible de lire la photo prise.");
  const blob = await response.blob();
  const mime = blob.type || "image/jpeg";
  const extension = mime.includes("png") ? "png" : "jpg";
  return new File([blob], `agora-photo-${Date.now()}.${extension}`, { type: mime, lastModified: Date.now() });
}

const API = import.meta.env.VITE_API_URL ?? window.location.origin;
const CHARTER_VERSION = "2026-12-20";
type User = { id: string; email: string; username: string; handle: string; account_type: string; verification_status: string; platform_roles: string[] };
type Server = { id: string; name: string; description: string; visibility: string; school_establishment?: string; category?: string; subcategory?: string; tags?: string[]; join_questions?: string[]; creator?: string; creator_handle?: string };
type Message = { id: string; author_id: string; author_username?: string; content: string; created_at: string; reply_to?:{id:string;content:string}|null; attachments?: {id:string;filename:string;url:string}[] };
type Channel = { id:string; name:string; type:"text"|"voice" };
type ServerChannelCategory = {id:string;name:string;position:number};
type ServerChannelMeta = {id:string;type:"text"|"voice";category_id:string|null;position:number;topic:string};
type Category = { slug: string; name: string; subcategories: string[] };

async function prepareSchoolCardUpload(file: File): Promise<File> {
  const maxBytes = 4.5 * 1024 * 1024;
  if (file.size <= maxBytes) return file;
  const objectUrl = URL.createObjectURL(file);
  try {
    const image = new Image();
    image.src = objectUrl;
    await new Promise<void>((resolve, reject) => {
      image.onload = () => resolve();
      image.onerror = () => reject(new Error("Impossible de lire cette image. Choisis une photo JPEG, PNG ou WebP."));
    });
    const scale = Math.min(1, 2000 / Math.max(image.naturalWidth, image.naturalHeight));
    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.round(image.naturalWidth * scale));
    canvas.height = Math.max(1, Math.round(image.naturalHeight * scale));
    const context = canvas.getContext("2d");
    if (!context) throw new Error("Compression indisponible sur cet appareil.");
    context.drawImage(image, 0, 0, canvas.width, canvas.height);
    for (const quality of [0.82, 0.72, 0.62, 0.52, 0.42]) {
      const blob = await new Promise<Blob | null>(resolve => canvas.toBlob(resolve, "image/jpeg", quality));
      if (blob && blob.size <= maxBytes) {
        const name = file.name.replace(/\.[^.]+$/, "") + ".jpg";
        return new File([blob], name, { type: "image/jpeg", lastModified: Date.now() });
      }
    }
    throw new Error("La photo reste trop volumineuse après compression. Essaie une photo moins grande.");
  } finally {
    URL.revokeObjectURL(objectUrl);
  }
}

async function request<T>(path: string, token?: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API}/api/v1${path}`, {
    ...init,
    headers: {
      ...(init?.body instanceof FormData ? {} : { "Content-Type": "application/json" }),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...init?.headers,
    },
  });
  const result = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(result.detail ?? "Une erreur est survenue.");
  return result as T;
}

export default function App() {
  const [token, setToken] = useState(() => {
    const saved = localStorage.getItem("agora-token");
    if (saved) return saved;
    // Migrate an existing session from older AGORA versions.
    const legacy = sessionStorage.getItem("agora-token");
    if (legacy) {
      localStorage.setItem("agora-token", legacy);
      sessionStorage.removeItem("agora-token");
    }
    return legacy ?? "";
  });
  const [theme, setTheme] = useState<"dark" | "light">(() => (localStorage.getItem("agora-theme") as "dark" | "light") || "dark");
  useEffect(() => { document.documentElement.dataset.theme = theme; localStorage.setItem("agora-theme", theme); }, [theme]);
  const [user, setUser] = useState<User | null>(null);
  const [charterAccepted, setCharterAccepted] = useState<boolean | null>(null);
  const [charterConfirmed, setCharterConfirmed] = useState(false);
  const [charterSubmitting, setCharterSubmitting] = useState(false);
  const [serverSidebarVisible, setServerSidebarVisible] = useState(() => localStorage.getItem("agora-server-sidebar") !== "hidden");
  const [mobileMoreOpen, setMobileMoreOpen] = useState(false);
  useEffect(() => {
    if (!token || user?.verification_status !== "verified") {
      document.documentElement.style.removeProperty("--agora-profile-accent");
      document.documentElement.style.removeProperty("--agora-profile-background");
      document.documentElement.style.removeProperty("--agora-profile-text");
      return;
    }
    let active = true;
    void request<{accent_color:string;background_color:string;text_color:string}>("/features/profile/appearance", token)
      .then(value => {
        if (!active) return;
        document.documentElement.style.setProperty("--agora-profile-accent", value.accent_color);
        document.documentElement.style.setProperty("--agora-profile-background", value.background_color);
        document.documentElement.style.setProperty("--agora-profile-text", value.text_color);
      }).catch(() => undefined);
    return () => { active = false; };
  }, [token, user?.verification_status]);
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [challengeToken, setChallengeToken] = useState("");
  const [twoFactorCode, setTwoFactorCode] = useState("");
  const [recoveryToken, setRecoveryToken] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [username, setUsername] = useState("");
  const [handle, setHandle] = useState("");
  const [schoolCardFile, setSchoolCardFile] = useState<File | null>(null);
  const [registrationType, setRegistrationType] = useState<"student" | "teacher">("student");
  const [requestedRole, setRequestedRole] = useState("teacher");
  const [registrationClasses, setRegistrationClasses] = useState<{id:string;name:string;school_year:string}[]>([]);
  const [registrationClassId, setRegistrationClassId] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [categories, setCategories] = useState<Category[]>([]);
  const [servers, setServers] = useState<Server[]>([]);
  const [selectedServer, setSelectedServer] = useState("");
  const [serverSettingsOpen, setServerSettingsOpen] = useState(false);
  const [channels, setChannels] = useState<Channel[]>([]);
  const [channelsServerId, setChannelsServerId] = useState("");
  const [serverChannelCategories,setServerChannelCategories]=useState<ServerChannelCategory[]>([]);
  const [serverChannelMeta,setServerChannelMeta]=useState<ServerChannelMeta[]>([]);
  const [collapsedChannelCategories,setCollapsedChannelCategories]=useState<string[]>([]);
  const [serverMembers, setServerMembers] = useState<{id:string;username:string;handle:string;role:string;role_badges?:string[]}[]>([]);
  const [membersVisible, setMembersVisible] = useState(true);
  const [selectedChannel, setSelectedChannel] = useState("");
  const [newChannelName, setNewChannelName] = useState("");
  const [newChannelType, setNewChannelType] = useState<"text"|"voice">("text");
  const [messages, setMessages] = useState<Message[]>([]);
  const [messageText, setMessageText] = useState("");
  const [replyTarget,setReplyTarget]=useState<Message|null>(null);
  const [threadTarget,setThreadTarget]=useState<Message|null>(null);
  const [messageSearchOpen,setMessageSearchOpen]=useState(false);
  const [messageSearch,setMessageSearch]=useState("");
  const [messageSearchResults,setMessageSearchResults]=useState<{id:string;content:string;created_at:string}[]>([]);
  const [pinnedMessageIds,setPinnedMessageIds]=useState<{message_id:string;content:string}[]>([]);
  const [reactionCounts,setReactionCounts]=useState<Record<string,{emoji:string;count:number}[]>>({});
  const [reactionPickerFor,setReactionPickerFor]=useState<string|null>(null);
  const [serverEmojis,setServerEmojis]=useState<{id:string;name:string;url:string}[]>([]);
  const [composerEmojiOpen,setComposerEmojiOpen]=useState(false);
  const [messageContextMenu,setMessageContextMenu]=useState<{message:Message;x:number;y:number}|null>(null);
  const [forwardMessage,setForwardMessage]=useState<Message|null>(null);
  const [forwardChannelId,setForwardChannelId]=useState("");

  const [messageFile, setMessageFile] = useState<File | null>(null);
  const [newServerName, setNewServerName] = useState("");
  const [newServerDescription, setNewServerDescription] = useState("");
  const [newServerVisibility, setNewServerVisibility] = useState<"public"|"request">("public");
  const [newServerCategory, setNewServerCategory] = useState("Scolaire");
  const [newServerSubcategory, setNewServerSubcategory] = useState("Mathématiques");
  const [newServerTags, setNewServerTags] = useState("");
  const [newServerQuestions, setNewServerQuestions] = useState("");
  const [joinQuestionnaire, setJoinQuestionnaire] = useState<{server:Server;questions:string[];answers:string[]} | null>(null);
  const [directoryQuery, setDirectoryQuery] = useState("");
  const [directoryCategory, setDirectoryCategory] = useState("");
  const [directorySubcategory, setDirectorySubcategory] = useState("");
  const [directoryServers, setDirectoryServers] = useState<Server[]>([]);
  const [reportMessage, setReportMessage] = useState<string | null>(null);
  const [page, setPageState] = useState<"directory" | "servers" | "moderation" | "suggestions" | "support" | "verification" | "profile" | "friends" | "messages" | "settings" | "features" | "staff" | "school" | "appeal" | "developers" | "donate" | "myreports">("directory");
  const setPage = (next: typeof page) => {
    setPageState(next);
    const paths: Record<typeof page, string> = { directory: "/directory", servers: selectedServer ? `/servers/${selectedServer}` : "/servers", moderation: "/moderation", suggestions: "/suggestions", support: "/support", verification: "/verification", profile: "/profile", friends: "/friends", messages: "/messages", settings: "/settings", features: "/features", staff: "/staff", school: "/school", appeal: "/appeal", developers: "/developers", donate: "/donate", myreports: "/my-reports" };
    if (window.location.pathname !== paths[next]) window.history.pushState({ agora: true }, "", paths[next]);
  };
  const [, setRouteRevision] = useState(0);
  const openConversation = (personId: string, from: "friends" | "messages") => {
    // A full navigation guarantees that the conversation route is mounted independently
    // of the current application shell and that ProfileFriends reads the route on startup.
    window.location.assign(`/${from}/${encodeURIComponent(personId)}`);
  };
  const [supportMessages, setSupportMessages] = useState<{ id: string; sender_user_id: string; body: string; created_at: string }[]>([]);
  const [supportText, setSupportText] = useState("");
  const [suggestions, setSuggestions] = useState<{ id: string; title: string; category: string; description: string; status: string; votes: number; staff_response: string }[]>([]);
  const [suggestionTitle, setSuggestionTitle] = useState("");
  const [suggestionCategory, setSuggestionCategory] = useState("feature");
  const [suggestionDescription, setSuggestionDescription] = useState("");
  const [suggestionStatuses, setSuggestionStatuses] = useState<Record<string, string>>({});
  const [suggestionResponses, setSuggestionResponses] = useState<Record<string, string>>({});

  useEffect(() => {
    const closeMenu=(event:MouseEvent)=>{if(!(event.target as HTMLElement|null)?.closest(".message-context-menu"))setMessageContextMenu(null);};
    const closeOnEscape=(event:KeyboardEvent)=>{if(event.key==="Escape"){setMessageContextMenu(null);setForwardMessage(null);}};
    document.addEventListener("pointerdown",closeMenu);document.addEventListener("keydown",closeOnEscape);
    return()=>{document.removeEventListener("pointerdown",closeMenu);document.removeEventListener("keydown",closeOnEscape);};
  },[]);

  useEffect(() => {
    if (!token || !selectedServer) { setServerMembers([]); return; }
    let active=true;
    void request<{id:string;username:string;handle:string;role:string}[]>(`/servers/${selectedServer}/members`,token)
      .then(items=>{if(active)setServerMembers(items);})
      .catch(()=>{if(active)setServerMembers([]);});
    return ()=>{active=false;};
  },[token,selectedServer]);

  async function loadWorkspace(activeToken: string) {
    const profile = await request<User>("/auth/me", activeToken);
    setUser(profile);
    const charter = await request<{accepted:boolean;version:string}>("/auth/charter/status", activeToken);
    setCharterAccepted(charter.accepted && charter.version === CHARTER_VERSION);
    if (profile.verification_status === "verified") {
      const [directory, ownServers] = await Promise.all([
        request<{ categories: Category[] }>("/directory/categories").catch(() => ({ categories: [] as Category[] })),
        request<Server[]>("/servers", activeToken).catch(() => [] as Server[]),
      ]);
      setCategories(directory.categories);
      setServers(ownServers);
      const routeParts = window.location.pathname.split("/").filter(Boolean);
      const route = routeParts[0] ?? "directory";
      const routeServer = route === "servers" ? routeParts[1] ?? "" : "";
      setServerSettingsOpen(route === "servers" && routeParts[2] === "settings");
      if (routeServer && ownServers.some((item) => item.id === routeServer)) {
        setSelectedServer(routeServer);
        setPageState("servers");
        if (routeParts[2] === "channels" && routeParts[3]) setSelectedChannel(routeParts[3]);
      } else if (route === "servers") {
        setSelectedServer("");
        setSelectedChannel("");
        setPageState("servers");
      } else if (route === "u") {
        setPageState("directory");
      } else if (["directory", "search", "moderation", "suggestions", "support", "verification", "profile", "friends", "messages", "settings", "features", "staff", "school", "appeal", "donate", "my-reports"].includes(route)) {
        setPageState(route === "search" ? "directory" : route === "my-reports" ? "myreports" : route as typeof page);
        if (route === "search") setDirectoryQuery(new URLSearchParams(window.location.search).get("q") ?? "");
      } else {
        setPageState("directory");
        window.history.replaceState({ agora: true }, "", "/directory");
      }
    }
  }

  useEffect(() => {
    const restoreRoute = () => {
      const parts = window.location.pathname.split("/").filter(Boolean);
      const known = ["directory","servers","moderation","suggestions","support","verification","profile","friends","messages","settings","features","staff","school","appeal","developers","donate","my-reports"];
      const route = parts[0] ?? "directory";
      if (route === "search") {
        setPageState("directory");
        setDirectoryQuery(new URLSearchParams(window.location.search).get("q") ?? "");
      } else if (known.includes(route)) setPageState(route === "my-reports" ? "myreports" : route as typeof page);
      if (route === "servers") { setSelectedServer(parts[1] ? decodeURIComponent(parts[1]) : ""); setServerSettingsOpen(parts[2] === "settings"); setSelectedChannel(parts[2] === "channels" && parts[3] ? decodeURIComponent(parts[3]) : ""); }
    };
    window.addEventListener("popstate", restoreRoute);
    restoreRoute();
    return () => window.removeEventListener("popstate", restoreRoute);
  }, []);
  useEffect(() => {
    if (mode === "register") {
      void request<{id:string;name:string;school_year:string}[]>("/features/public/classes").then(items => setRegistrationClasses(items)).catch(() => setRegistrationClasses([]));
    }
  }, [mode]);

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const actionToken = params.get("token");
    if (window.location.pathname === "/verify-email" && actionToken) {
      void request("/auth/verify-email", undefined, {
        method: "POST", body: JSON.stringify({ token: actionToken }),
      }).then(() => setNotice("Adresse e-mail vérifiée. L'équipe AGORA pourra ensuite valider ton compte."))
        .catch((cause: unknown) => setError(cause instanceof Error ? cause.message : "Lien invalide."));
      window.history.replaceState({}, "", "/");
    } else if (window.location.pathname === "/reset-password" && actionToken) {
      setRecoveryToken(actionToken);
    }
  }, []);

  useEffect(() => {
    if (token) {
      const inviteParts = window.location.pathname.split("/");
      const inviteCode = inviteParts.length === 3 && inviteParts[1] === "invite" ? inviteParts[2] : "";
      if (inviteCode) {
        void request<{server_id:string}>("/invites/" + inviteCode + "/accept", token, {method:"POST"})
          .then(async result => { window.history.replaceState({}, "", "/"); await loadWorkspace(token); setSelectedServer(result.server_id); setPage("servers"); })
          .catch((cause:unknown)=>setError(cause instanceof Error?cause.message:"Invitation invalide."));
      } else {
        void loadWorkspace(token).catch((cause: unknown) => {
        localStorage.removeItem("agora-token");
    sessionStorage.removeItem("agora-token");
        setToken("");
        setError(cause instanceof Error ? cause.message : "Session invalide.");
        });
      }
    }
  }, [token]);

  useEffect(() => {
    if (token && user?.verification_status !== "verified") {
      void request<typeof supportMessages>("/support/messages", token).then(setSupportMessages)
        .catch((cause: unknown) => setError(cause instanceof Error ? cause.message : "Assistance indisponible."));
    }
  }, [token, user]);

  useEffect(() => {
    if (token && page === "suggestions" && user?.verification_status === "verified") {
      void request<typeof suggestions>("/suggestions", token).then(setSuggestions)
        .catch((cause: unknown) => setError(cause instanceof Error ? cause.message : "Chargement impossible."));
    }
  }, [token, page, user]);

  useEffect(() => {
    let active = true;
    setChannelsServerId("");
    setChannels([]);
    setServerChannelCategories([]);
    setServerChannelMeta([]);
    setSelectedChannel("");
    setMessages([]);
    if (token && selectedServer && user?.verification_status === "verified") {
      void Promise.all([
        request<Channel[]>(`/servers/${selectedServer}/channels`, token),
        request<{categories:ServerChannelCategory[];channels:ServerChannelMeta[]}>(`/servers/${selectedServer}/channel-categories`,token),
      ]).then(([items,layout]) => {
          if (!active) return;
          setChannels(items);
          setServerChannelCategories(layout.categories);
          setServerChannelMeta(layout.channels);
          setSelectedChannel(current => items.some(item => item.id === current) ? current : (items.find(item => item.type === "text")?.id ?? ""));
          setChannelsServerId(selectedServer);
        })
        .catch((cause: unknown) => { if (active) setError(cause instanceof Error ? cause.message : "Chargement des salons impossible."); });
    }
    return () => { active = false; };
  }, [token, selectedServer, user]);

  useEffect(() => {
    if (channelsServerId !== selectedServer) { setMessages([]); return; }
    const channel = channels.find(item => item.id === selectedChannel);
    if (!token || !selectedServer || !channel || channel.type !== "text") { setMessages([]); return; }
    let active = true;
    let timer: number | undefined;
    let loading = false;
    let hasLoaded = false;
    const refresh = async () => {
      if (!active || document.visibilityState === "hidden" || loading) return;
      loading = true;
      try {
        const latest = await request<Message[]>(`/servers/${selectedServer}/channels/${selectedChannel}/messages`, token);
        hasLoaded = true;
        if (active) setMessages(current => {
          if (current.length === latest.length && current.every((item, index) =>
            item.id === latest[index]?.id &&
            item.content === latest[index]?.content &&
            item.attachments?.length === latest[index]?.attachments?.length
          )) return current;
          return latest;
        });
      } catch (cause) {
        if (active && !hasLoaded) setError(cause instanceof Error ? cause.message : "Chargement des messages impossible.");
      } finally {
        loading = false;
        if (active) timer = window.setTimeout(() => void refresh(), 5000);
      }
    };
    const onVisibilityChange = () => {
      if (document.visibilityState === "visible") {
        if (timer !== undefined) window.clearTimeout(timer);
        void refresh();
      }
    };
    void refresh();
    document.addEventListener("visibilitychange", onVisibilityChange);
    return () => {
      active = false;
      if (timer !== undefined) window.clearTimeout(timer);
      document.removeEventListener("visibilitychange", onVisibilityChange);
    };
  }, [token, selectedServer, selectedChannel, channels, channelsServerId]);
  useEffect(()=>{
    if(!token||!selectedChannel||!selectedServer)return;
    let active=true;
    setMessageText("");
    void request<{content:string}>(`/workspace/channels/${selectedChannel}/draft`,token)
      .then(data=>{if(active&&data.content)setMessageText(current=>current||data.content);})
      .catch(()=>{});
    return()=>{active=false;};
  },[token,selectedChannel,selectedServer]);
  useEffect(()=>{
    const hash=window.location.hash;
    if(!hash.startsWith("#message-"))return;
    const messageId=hash.slice("#message-".length);
    if(!messageId||!messages.some(item=>item.id===messageId))return;
    const timer=window.setTimeout(()=>document.getElementById(`message-${messageId}`)?.scrollIntoView({behavior:"smooth",block:"center"}),80);
    return()=>window.clearTimeout(timer);
  },[messages,selectedServer,selectedChannel]);

  useEffect(()=>{
    if(!token||!selectedChannel||!messageText.trim())return;
    const timer=window.setTimeout(()=>{void fetch(`${API}/api/v1/workspace/channels/${selectedChannel}/draft`,{
      method:"PUT",headers:{"Authorization":`Bearer ${token}`,"Content-Type":"application/json"},
      body:JSON.stringify({content:messageText})
    }).catch(()=>{});},700);
    return()=>window.clearTimeout(timer);
  },[token,selectedChannel,messageText]);


  useEffect(() => {
    if (token && page === "directory") {
      const params = new URLSearchParams();
      if (directoryQuery.trim()) params.set("q", directoryQuery.trim());
      if (directoryCategory) params.set("category", directoryCategory);
      if (directorySubcategory) params.set("subcategory", directorySubcategory);
      void request<Server[]>("/directory/servers?" + params.toString(), token).then(setDirectoryServers)
        .catch((cause: unknown) => setError(cause instanceof Error ? cause.message : "Annuaire indisponible."));
    }
  }, [token, page, directoryQuery, directoryCategory, directorySubcategory]);
  async function authenticate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setNotice("");
    try {
      if (mode === "register") {
        if (registrationType === "student" && !schoolCardFile) throw new Error("Ajoute une photo de ta carte scolaire pour continuer.");
        const uploadFile = registrationType === "student" && schoolCardFile ? await prepareSchoolCardUpload(schoolCardFile) : null;

        await request("/auth/register", undefined, {
          method: "POST",
          body: JSON.stringify({
            email,
            username,
            handle,
            account_type: registrationType,
            requested_role: registrationType === "teacher" ? requestedRole : null,
            classroom_id: registrationType === "student" ? (registrationClassId || null) : null,
            password,
          }),
        });

        const loginResult = await request<{ access_token: string }>("/auth/login", undefined, {
          method: "POST",
          body: JSON.stringify({ email, password }),
        });
        if (!loginResult.access_token) {
          throw new Error("Compte créé. Connecte-toi pour envoyer ta carte scolaire.");
        }

        localStorage.setItem("agora-token", loginResult.access_token);
        setToken(loginResult.access_token);

        if (uploadFile) {
          const formData = new FormData();
          formData.append("file", uploadFile);
          await request("/auth/school-card", loginResult.access_token, { method: "POST", body: formData });
        }
        setSchoolCardFile(null);
        setNotice(registrationType === "student" ? "Compte créé ! Vérifie ton e-mail ; l’équipe AGORA examinera ensuite ta carte scolaire." : "Demande de compte scolaire créée ! Vérifie ton e-mail. L’équipe AGORA examinera ta demande avant d’activer ton rôle.");
        return;
      }
      if (challengeToken) {
        const result = await request<{ access_token: string }>("/auth/2fa/login", undefined, {
          method: "POST", body: JSON.stringify({ challenge_token: challengeToken, code: twoFactorCode }),
        });
        localStorage.setItem("agora-token", result.access_token);
        setToken(result.access_token);
        setChallengeToken("");
        return;
      }
      const result = await request<{ access_token?: string; requires_2fa?: string; challenge_token?: string }>("/auth/login", undefined, {
        method: "POST", body: JSON.stringify({ email, password }),
      });
      if (result.requires_2fa && result.challenge_token) { setChallengeToken(result.challenge_token); setNotice("Saisis le code de ton application d'authentification."); return; }
      if (!result.access_token) throw new Error("Réponse de connexion invalide.");
      localStorage.setItem("agora-token", result.access_token);
      setToken(result.access_token);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Connexion impossible.");
    }
  }

  async function logout() {
    try { await request("/auth/logout", token, { method: "POST" }); } catch { /* local logout still clears the session */ }
    localStorage.removeItem("agora-token");
        sessionStorage.removeItem("agora-token");
    sessionStorage.removeItem("agora-last-server");
    setToken("");
    setUser(null);
    setServers([]);
    setSelectedServer("");
    setMessages([]);
  }

  async function createServer(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    try {
      const created = await request<Server>("/servers", token, {
        method: "POST",
        body: JSON.stringify({ name: newServerName, description: newServerDescription, visibility: newServerVisibility, category: newServerCategory, subcategory: newServerSubcategory, tags: newServerTags.split(",").map(tag => tag.trim()).filter(Boolean), join_questions: newServerQuestions.split("\n").map(question => question.trim()).filter(Boolean).slice(0,8) }),
      });
      setServers((current) => [created, ...current]);
      setNewServerName("");
      setNewServerDescription("");
      setNewServerTags("");
      setNewServerQuestions("");
      setSelectedServer(created.id);
      setSelectedChannel("");
      window.history.pushState({ agora: true }, "", `/servers/${created.id}`);
      sessionStorage.setItem("agora-last-server", created.id);
      setPage("servers");
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Création impossible."); }
  }

  async function openServer(server: Server) {
    setError("");
    try {
      if (server.visibility === "request") {
        const questions = server.join_questions ?? [];
        if (questions.length) {
          setJoinQuestionnaire({server,questions,answers:questions.map(()=>"")});
          return;
        }
        const joined = await request<{ joined: boolean; request_pending?: boolean }>(`/servers/${server.id}/join`, token, { method: "POST", body: JSON.stringify({answers:[]}) });
        if (joined.request_pending) { setNotice("Ta demande d'accès a été envoyée au propriétaire du serveur."); return; }
      } else {
        await request<{ joined: boolean }>(`/servers/${server.id}/join`, token, { method: "POST" });
      }
      setSelectedServer(server.id);
      setSelectedChannel("");
      window.history.pushState({ agora: true }, "", `/servers/${server.id}`);
      sessionStorage.setItem("agora-last-server", server.id);
      setPage("servers");
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Accès impossible."); }
  }

  useEffect(()=>{if(!token||!selectedServer){setServerEmojis([]);return;}let active=true;void request<{id:string;name:string;url:string}[]>(`/servers/${selectedServer}/emojis`,token).then(items=>{if(active)setServerEmojis(items);}).catch(()=>{if(active)setServerEmojis([]);});return()=>{active=false;};},[token,selectedServer]);

  function renderServerEmojiText(content:string){const parts=content.split(/(:[a-z0-9_]{2,32}:)/g);return parts.map((part,index)=>{const name=part.match(/^:([a-z0-9_]{2,32}):$/)?.[1];const emoji=name?serverEmojis.find(item=>item.name===name):undefined;return emoji?<img key={`${emoji.id}-${index}`} src={`${API}${emoji.url}`} alt={`:${emoji.name}:`} title={`:${emoji.name}:`} style={{width:24,height:24,objectFit:"contain",verticalAlign:"middle"}}/>:part;});}

  async function reactToMessage(messageId:string,emoji:string){
    try{const data=await request<{reactions:{emoji:string;count:number}[]}>(`/workspace/messages/${messageId}/reactions`,token,{method:"POST",body:JSON.stringify({emoji})});setReactionCounts(current=>({...current,[messageId]:data.reactions}));}
    catch(cause){setError(cause instanceof Error?cause.message:"Réaction impossible.");}
  }
  async function pinMessage(messageId:string){
    try{await request(`/workspace/messages/${messageId}/pin`,token,{method:"POST"});setNotice("Message épinglé.");await loadPins();}
    catch(cause){setError(cause instanceof Error?cause.message:"Épinglage impossible.");}
  }
  async function copyMessageLink(messageId:string){
    const url=new URL(`/servers/${selectedServer}/channels/${selectedChannel}#message-${messageId}`,window.location.origin).toString();
    try{await navigator.clipboard.writeText(url);setNotice("Lien du message copié.");}
    catch{setNotice("Impossible de copier le lien. Vérifie les autorisations du navigateur.");}
    setMessageContextMenu(null);
  }

  async function deleteMessage(message:Message){
    if(!window.confirm("Supprimer définitivement ce message ?"))return;
    try{await request(`/messages/${message.id}`,token,{method:"DELETE"});setMessages(current=>current.filter(item=>item.id!==message.id));setMessageContextMenu(null);setNotice("Message supprimé.");}
    catch(cause){setError(cause instanceof Error?cause.message:"Suppression impossible.");}
  }
  async function forwardMessageToChannel(){
    if(!forwardMessage||!forwardChannelId)return;
    try{await request(`/servers/${selectedServer}/channels/${forwardChannelId}/messages`,token,{method:"POST",body:JSON.stringify({content:"↪ Message transféré :\n"+forwardMessage.content})});setForwardMessage(null);setForwardChannelId("");setMessageContextMenu(null);setNotice("Message transféré.");}
    catch(cause){setError(cause instanceof Error?cause.message:"Transfert impossible.");}
  }
  async function searchMessages(){
    if(messageSearch.trim().length<2)return;
    try{const rows=await request<{id:string;content:string;created_at:string}[]>(`/workspace/search?q=${encodeURIComponent(messageSearch)}&server_id=${selectedServer}`,token);setMessageSearchResults(rows);}
    catch(cause){setError(cause instanceof Error?cause.message:"Recherche impossible.");}
  }
  async function loadPins(){
    if(!selectedServer)return;
    try{const rows=await request<{message_id:string;content:string}[]>(`/workspace/servers/${selectedServer}/pins`,token);setPinnedMessageIds(rows);}
    catch(cause){setError(cause instanceof Error?cause.message:"Chargement des épingles impossible.");}
  }

  async function sendMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedServer || (!messageText.trim() && !messageFile)) return;
    setError("");
    try {
      const channel = channels.find(item => item.id === selectedChannel);
      if (!channel || channel.type !== "text") throw new Error("Sélectionne un salon textuel.");
      const sent = await request<{id:string}>(`/servers/${selectedServer}/channels/${selectedChannel}/messages`, token, {
        method: "POST", body: JSON.stringify({ content: messageText || (messageFile ? "Pièce jointe" : "") }),
      });
      if(replyTarget) await request(`/workspace/messages/${sent.id}/reply`,token,{method:"POST",body:JSON.stringify({reply_to_message_id:replyTarget.id})});
      if (messageFile) {
        const form = new FormData(); form.append("file", messageFile);
        await request(`/files?server_id=${selectedServer}&message_id=${sent.id}`, token, {method:"POST", body:form});
      }
      if(selectedChannel) await request(`/workspace/channels/${selectedChannel}/draft`,token,{method:"DELETE"});
      setMessageText(""); setMessageFile(null); setReplyTarget(null);
      setMessages(await request<Message[]>(`/servers/${selectedServer}/channels/${selectedChannel}/messages`, token));
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Envoi impossible."); }
  }

  async function createSuggestion(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    try {
      await request("/suggestions", token, { method: "POST", body: JSON.stringify({
        title: suggestionTitle, category: suggestionCategory, description: suggestionDescription,
      }) });
      setSuggestionTitle("");
      setSuggestionDescription("");
      setSuggestions(await request<typeof suggestions>("/suggestions", token));
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Envoi impossible."); }
  }

  async function voteSuggestion(id: string) {
    try {
      await request(`/suggestions/${id}/vote`, token, { method: "POST" });
      setSuggestions(await request<typeof suggestions>("/suggestions", token));
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Vote impossible."); }
  }

  async function updateSuggestion(id: string, currentStatus: string, currentResponse: string) {
    try {
      await request(`/suggestions/${id}`, token, {
        method: "PATCH",
        body: JSON.stringify({
          status: suggestionStatuses[id] ?? currentStatus,
          staff_response: suggestionResponses[id] ?? currentResponse,
        }),
      });
      setSuggestions(await request<typeof suggestions>("/suggestions", token));
      setNotice("Suggestion mise à jour.");
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Mise à jour impossible."); }
  }

  if (!token || !user) {
    if (recoveryToken) {
      return <main className="auth-shell"><section className="auth-panel"><div className="brand-mark">A</div><h1>Nouveau mot de passe</h1>
        <form className="auth-form" onSubmit={async event => {
          event.preventDefault();
          try {
            await request("/auth/password-reset/confirm", undefined, {method:"POST", body:JSON.stringify({token:recoveryToken,password:newPassword})});
            setRecoveryToken(""); setNewPassword(""); setNotice("Mot de passe modifié. Tu peux te connecter.");
            window.history.replaceState({}, "", "/");
          } catch (cause) { setError(cause instanceof Error ? cause.message : "Réinitialisation impossible."); }
        }}>
          <label>Nouveau mot de passe</label><input type="password" value={newPassword} onChange={e=>setNewPassword(e.target.value)} minLength={12} maxLength={128} required/>
          <button type="submit">Modifier le mot de passe</button>
        </form>
        {error && <p className="form-error">{error}</p>}
      </section></main>;
    }
    return <main className="auth-shell">
      <section className="auth-panel">
        <div className="brand-mark">A</div>
        <p className="eyebrow">AGORA · ESPACE COMMUNAUTAIRE</p>
        <h1>{mode === "login" ? "Se connecter" : "Créer un compte"}</h1>
        <p className="muted">Un espace pour apprendre, créer et échanger.</p>
        <form onSubmit={authenticate} className="auth-form" autoComplete="on">
          {mode === "register" && <>
            <label htmlFor="username">Nom affiché</label>
            <input id="username" value={username} onChange={(e) => setUsername(e.target.value)} required minLength={2} maxLength={40} />
            <label htmlFor="handle">Identifiant unique</label>
            <input id="handle" value={handle} onChange={(e) => setHandle(e.target.value)} required minLength={3} maxLength={32} pattern="[A-Za-z0-9_]+" />
            <label htmlFor="registration-type">Type de compte</label>
            <select id="registration-type" value={registrationType} onChange={e=>setRegistrationType(e.target.value as "student" | "teacher")}><option value="student">Élève / étudiant</option><option value="teacher">Personnel scolaire / parent</option></select>
            {registrationType === "student" ? <>
              <label htmlFor="registration-class">Ta classe</label>
              <select id="registration-class" value={registrationClassId} onChange={e=>setRegistrationClassId(e.target.value)} required><option value="">Choisir ta classe</option>{registrationClasses.map(item=><option key={item.id} value={item.id}>{item.name} · {item.school_year}</option>)}</select>
              <label htmlFor="school-card">Photo de ta carte scolaire</label>
              <input id="school-card" type="file" accept="image/jpeg,image/png,image/webp" onChange={(event) => setSchoolCardFile(event.target.files?.[0] ?? null)} />{Capacitor.isNativePlatform() && <button type="button" onClick={() => void captureNativePhoto().then(setSchoolCardFile).catch(cause => setError(cause instanceof Error ? cause.message : "Ouverture de la caméra impossible."))}>Prendre une photo</button>}
              <small>JPEG, PNG ou WebP · 5 Mo maximum. Masque les informations inutiles avant l'envoi.</small>
            </> : <>
              <label htmlFor="requested-role">Ta fonction</label>
              <select id="requested-role" value={requestedRole} onChange={e=>setRequestedRole(e.target.value)}><option value="teacher">Professeur</option><option value="cpe">CPE</option><option value="school_admin">Direction</option><option value="school_staff">Personnel scolaire</option><option value="parent">Parent</option></select>
              <small>La demande sera vérifiée manuellement. Aucun accès communautaire ne sera accordé avant validation par AGORA.</small>
            </>}
          </>}
          <label htmlFor="email">Adresse e-mail</label>
          <input id="email" name="email" type="email" inputMode="email" autoCapitalize="none" autoCorrect="off" spellCheck={false} autoComplete={mode === "login" ? "username" : "email"} value={email} onChange={(e) => setEmail(e.target.value)} required />
          <label htmlFor="password">Mot de passe</label>
          <input id="password" name="password" type="password" autoComplete={mode === "login" ? "current-password" : "new-password"} value={password} onChange={(e) => setPassword(e.target.value)} required minLength={mode === "register" ? 12 : 1} />
          {challengeToken && <><label htmlFor="two-factor-code">Code de double authentification</label><input id="two-factor-code" inputMode="numeric" pattern="[0-9]{6}" maxLength={6} value={twoFactorCode} onChange={e=>setTwoFactorCode(e.target.value)} required /></>}
      {error && <p className="form-error" role="alert">{error}</p>}
          {notice && <p className="success-note" role="status">{notice}</p>}
          <button type="submit">{mode === "login" ? "Connexion" : "Créer mon compte"}</button>
        </form>
        {mode === "login" && <button className="text-button" onClick={async()=>{try{await request("/auth/password-reset/request",undefined,{method:"POST",body:JSON.stringify({email})});setNotice("Si cette adresse existe, un e-mail de réinitialisation sera envoyé.");}catch(cause){setError(cause instanceof Error?cause.message:"Demande impossible.");}}}>Mot de passe oublié ?</button>}
      <button className="text-button" onClick={() => { setMode(mode === "login" ? "register" : "login"); setChallengeToken(""); setError(""); setNotice(""); }}>
          {mode === "login" ? "Créer un compte" : "J'ai déjà un compte"}
        </button>
        <small>Les comptes doivent être vérifiés avant de rejoindre la communauté.</small>
      </section>
    </main>;
  }

  async function sendSupportMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!supportText.trim()) return;
    try {
      await request("/support/messages", token, { method: "POST", body: JSON.stringify({ body: supportText }) });
      setSupportText("");
      setSupportMessages(await request<typeof supportMessages>("/support/messages", token));
    } catch (cause) { setError(cause instanceof Error ? cause.message : "Envoi impossible."); }
  }

  async function submitSchoolCard(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!schoolCardFile) {
      setError("Sélectionne une photo de ta carte scolaire.");
      return;
    }
    setError("");
    setNotice("");
    try {
      const uploadFile = await prepareSchoolCardUpload(schoolCardFile);
      const formData = new FormData();
      formData.append("file", uploadFile);
      await request("/auth/school-card", token, {
        method: "POST",
        body: formData,
      });
      setSchoolCardFile(null);
      setNotice("Carte scolaire envoyée. Elle sera supprimée après la décision de vérification.");
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "Envoi de la carte impossible.");
    }
  }

  if (user.verification_status !== "verified") {
    return <main className="auth-shell"><section className="auth-panel support-panel">
      <div className="brand-mark">A</div><p className="eyebrow">VÉRIFICATION DU COMPTE</p>
      <h1>Assistance AGORA</h1>
      <p className="muted">{user.account_type === "teacher" ? "Ta demande de compte scolaire est en attente. L’équipe AGORA vérifiera ta fonction avant d’activer ton rôle. Tu peux contacter l’assistance en attendant." : "Ton compte est en attente de vérification. Envoie ta carte scolaire pour confirmer ton statut d’élève. Les autres espaces restent verrouillés jusque-là."}</p>
      {user.account_type === "student" && <>
        <form className="support-composer" onSubmit={submitSchoolCard}>
          <label htmlFor="pending-school-card">Carte scolaire (JPEG, PNG ou WebP · 5 Mo maximum)</label>
          <input id="pending-school-card" type="file" accept="image/jpeg,image/png,image/webp" onChange={(event) => setSchoolCardFile(event.target.files?.[0] ?? null)} />{Capacitor.isNativePlatform() && <button type="button" onClick={() => void captureNativePhoto().then(setSchoolCardFile).catch(cause => setError(cause instanceof Error ? cause.message : "Ouverture de la caméra impossible."))}>Prendre une photo</button>}
          <button type="submit">Envoyer la carte scolaire</button>
        </form>
        <small>La carte est privée, consultable uniquement par les administrateurs et supprimée après leur décision. Masque les informations inutiles.</small>
      </>}
      {notice && <p className="success-note" role="status">{notice}</p>}
      <div className="support-chat">{supportMessages.map((message) => <article key={message.id}><small>{message.sender_user_id === user.id ? "Toi" : "Équipe AGORA"}</small><p>{message.body}</p></article>)}</div>
      <button className="text-button" onClick={async()=>{try{await request("/auth/resend-verification",token,{method:"POST"});setNotice("Un nouvel e-mail de vérification a été demandé.");}catch(cause){setError(cause instanceof Error?cause.message:"Envoi impossible.");}}}>Renvoyer l'e-mail de vérification</button>
      <form className="support-composer" onSubmit={sendSupportMessage}><textarea value={supportText} onChange={(e) => setSupportText(e.target.value)} placeholder="Écrire à l'assistance…" maxLength={4000} required /><button type="submit">Envoyer</button></form>
      {error && <p className="form-error">{error}</p>}
      <button className="text-button" onClick={logout}>Se déconnecter</button>
    </section></main>;
  }

  if (charterAccepted === null) {
    return <main className="auth-shell"><section className="auth-panel"><div className="brand-mark">A</div><h1>Préparation de ton espace</h1><p className="muted">Vérification de la charte AGORA…</p></section></main>;
  }

  const directMessageParts = window.location.pathname.split("/").filter(Boolean);
  if (directMessageParts.length === 2 && (directMessageParts[0] === "friends" || directMessageParts[0] === "messages")) {
    const directMessageMode = directMessageParts[0] as "friends" | "messages";
    return <ProfileFriends
      token={token}
      user={user}
      mode={directMessageMode}
      onOpenConversation={(id) => openConversation(id, directMessageMode)}
      onCloseConversation={() => {
        setPageState(directMessageMode);
        setRouteRevision((revision) => revision + 1);
      }}
    />;
  }

  const publicProfileParts = window.location.pathname.split("/").filter(Boolean);
  if (publicProfileParts.length === 2 && publicProfileParts[0] === "u") {
    return <PublicProfile token={token} handle={decodeURIComponent(publicProfileParts[1])} onBack={() => window.location.assign("/directory")}/>;
  }

  if (charterAccepted === false) {
    return <main className="auth-shell charter-shell"><section className="charter-panel" aria-labelledby="charter-title">
      <div className="brand-mark">A</div><p className="eyebrow">AVANT DE REJOINDRE AGORA</p><h1 id="charter-title">La charte de la communauté</h1>
      <p className="muted">AGORA est un espace scolaire partagé. Ces règles s’appliquent à tous les membres, dans les serveurs, les salons vocaux et les messages privés.</p>
      <div className="charter-content"><h2>Respect et bienveillance</h2><p>Respecte les autres membres. Les insultes, le harcèlement, les menaces, la discrimination et l’intimidation n’ont pas leur place ici.</p><h2>Un espace dédié aux études</h2><p>Utilise AGORA pour apprendre, échanger, créer et t’entraider. Évite le spam, les contenus perturbateurs et les publications sans rapport répétées.</p><h2>Vie privée et sécurité</h2><p>Ne partage pas les informations personnelles, photos ou conversations d’une autre personne sans son accord. Ne communique jamais tes mots de passe ni tes codes de connexion.</p><h2>Contenus et signalements</h2><p>Ne publie pas de contenu illégal, dangereux ou portant atteinte aux droits d’autrui. Signale les comportements ou contenus problématiques à l’équipe AGORA.</p><h2>Modération</h2><p>Respecte les décisions de modération et les règles propres à chaque serveur. Les abus peuvent entraîner la suppression de contenus ou une sanction du compte.</p></div>
      <label className="charter-consent"><input type="checkbox" checked={charterConfirmed} onChange={event=>setCharterConfirmed(event.target.checked)}/><span>J’ai lu la charte et je m’engage à la respecter.</span></label>
      <button type="button" disabled={!charterConfirmed || charterSubmitting} onClick={async()=>{setCharterSubmitting(true);setError("");try{await request("/auth/charter/accept",token,{method:"POST",body:JSON.stringify({version:CHARTER_VERSION})});setCharterAccepted(true);setCharterConfirmed(false);}catch(cause){setError(cause instanceof Error?cause.message:"Impossible d’enregistrer ton acceptation.");}finally{setCharterSubmitting(false);}}}>{charterSubmitting?"Enregistrement…":"J’accepte la charte"}</button>
      {error&&<p className="form-error" role="alert">{error}</p>}
    </section></main>;
  }

  return <main className={`shell theme-${theme}${serverSidebarVisible ? "" : " server-sidebar-hidden"}`}>
    <aside className="rail"><div className="brand-mark" aria-label="AGORA">A</div><nav aria-label="Navigation principale" className="rail-navigation">
      <div className="rail-section">
        <p className="rail-section-title">Découvrir</p>
        <button aria-label="Annuaire" title="Annuaire" className={page === "directory" ? "active" : ""} onClick={() => setPage("directory")}><span className="nav-icon">⌕</span><span className="nav-label">Annuaire</span></button>
        <button aria-label="Mes serveurs" title="Mes serveurs" className={page === "servers" ? "active" : ""} onClick={() => setPage("servers")}><span className="nav-icon">▦</span><span className="nav-label">Serveurs</span></button>
        <button aria-label="Suggestions" title="Suggestions" className={page === "suggestions" ? "active" : ""} onClick={() => setPage("suggestions")}><span className="nav-icon">✧</span><span className="nav-label">Suggestions</span></button>
      </div>
      <details className="rail-section" open={["profile","friends","messages","settings"].includes(page)}>
        <summary>Mon espace</summary>
        <button aria-label="Profil" title="Profil" className={page === "profile" ? "active" : ""} onClick={() => setPage("profile")}><span className="nav-icon">◎</span><span className="nav-label">Profil</span></button>
        <button aria-label="Amis" title="Amis" className={page === "friends" ? "active" : ""} onClick={() => setPage("friends")}><span className="nav-icon">♧</span><span className="nav-label">Amis</span></button>
        <button aria-label="Messages" title="Messages" className={page === "messages" ? "active" : ""} onClick={() => setPage("messages")}><span className="nav-icon">▤</span><span className="nav-label">Messages</span></button>
        <button aria-label="Paramètres" title="Paramètres" className={page === "settings" ? "active" : ""} onClick={() => setPage("settings")}><span className="nav-icon">⚙</span><span className="nav-label">Paramètres</span></button>
      </details>
      <details className="rail-section" open={["features","school","appeal","developers"].includes(page)}>
        <summary>Établissement & outils</summary>
        <button aria-label="Classes et plus" title="Classes & Plus" className={page === "features" ? "active" : ""} onClick={() => setPage("features")}><span className="nav-icon">▧</span><span className="nav-label">Classes & Plus</span></button>
        <button aria-label="Espace scolaire" title="École & communauté" className={page === "school" ? "active" : ""} onClick={() => setPage("school")}><span className="nav-icon">▤</span><span className="nav-label">École & communauté</span></button>
        <button aria-label="Mes signalements" title="Mes signalements" className={page === "myreports" ? "active" : ""} onClick={() => setPage("myreports")}><span className="nav-icon">⚑</span><span className="nav-label">Mes signalements</span></button>
       <button aria-label="Mes recours" title="Mes recours" className={page === "appeal" ? "active" : ""} onClick={() => setPage("appeal")}><span className="nav-icon">⚖</span><span className="nav-label">Mes recours</span></button>
        <button aria-label="Développeurs" title="Développeurs" className={page === "developers" ? "active" : ""} onClick={() => setPage("developers")}><span className="nav-icon">⌘</span><span className="nav-label">Développeurs</span></button>
      </details>
      {user.platform_roles.some((role) => ["moderator", "admin", "founder"].includes(role)) && <details className="rail-section" open={["staff","moderation","support","verification"].includes(page)}>
        <summary>Administration</summary>
        <button aria-label="Centre du personnel" title="Centre du personnel" className={page === "staff" ? "active" : ""} onClick={() => setPage("staff")}><span className="nav-icon">♙</span><span className="nav-label">Personnel</span></button>
        <button aria-label="Modération" title="Modération" className={page === "moderation" ? "active" : ""} onClick={() => setPage("moderation")}><span className="nav-icon">⚑</span><span className="nav-label">Modération</span></button>
        <button aria-label="Assistance" title="Assistance" className={page === "support" ? "active" : ""} onClick={() => setPage("support")}><span className="nav-icon">?</span><span className="nav-label">Assistance</span></button>
        {user.platform_roles.some((role) => ["admin", "founder"].includes(role)) && <button aria-label="Vérifications" title="Vérifications" className={page === "verification" ? "active" : ""} onClick={() => setPage("verification")}><span className="nav-icon">✓</span><span className="nav-label">Vérifications</span></button>}
      </details>}
      </nav>
    </aside>
    <nav className="mobile-bottom-nav" aria-label="Navigation mobile">
      <button type="button" className={page==="directory"?"active":""} onClick={()=>{setPage("directory");setMobileMoreOpen(false);}}><span>⌕</span><small>Annuaire</small></button>
      <button type="button" className={page==="servers"?"active":""} onClick={()=>{setPage("servers");setMobileMoreOpen(false);}}><span>▦</span><small>Serveurs</small></button>
      <button type="button" className={page==="messages"?"active":""} onClick={()=>{setPage("messages");setMobileMoreOpen(false);}}><span>▤</span><small>Messages</small></button>
      <button type="button" className={page==="profile"?"active":""} onClick={()=>{setPage("profile");setMobileMoreOpen(false);}}><span>◎</span><small>Profil</small></button>
      <button type="button" className={mobileMoreOpen?"active":""} aria-expanded={mobileMoreOpen} onClick={()=>setMobileMoreOpen(value=>!value)}><span>•••</span><small>Plus</small></button>
    </nav>
    {mobileMoreOpen && <div className="mobile-more-backdrop" onClick={()=>setMobileMoreOpen(false)}>
      <nav className="mobile-more-menu" aria-label="Toutes les rubriques" onClick={event=>event.stopPropagation()}>
        <strong>Tout AGORA</strong>
        {[
          ["friends","Amis","♧"],["suggestions","Suggestions","✧"],["settings","Paramètres","⚙"],
          ["features","Classes & Plus","▧"],["school","École & communauté","▤"],
          ["myreports","Mes signalements","⚑"],["appeal","Mes recours","⚖"],["developers","Développeurs","⌘"],
          ...(user.platform_roles.some(role=>["moderator","admin","founder"].includes(role))?[["staff","Personnel","♙"],["moderation","Modération","⚑"],["support","Assistance","?"],...(user.platform_roles.some(role=>["admin","founder"].includes(role))?[["verification","Vérifications","✓"]]:[])]:[])
        ].map(([target,label,icon])=><button type="button" key={target} className={page===target?"active":""} onClick={()=>{setPage(target as typeof page);setMobileMoreOpen(false);}}><span>{icon}</span>{label}</button>)}
      </nav>
    </div>}
    <section className="content">
      <header className="topbar"><div><span className="topbar-kicker">ESPACE COMMUNAUTAIRE</span><strong className="topbar-greeting">Bonjour, {user.username}</strong></div><div className="topbar-actions">{page === "servers" && <button className="sidebar-toggle" type="button" onClick={()=>setServerSidebarVisible(value=>{const next=!value;localStorage.setItem("agora-server-sidebar",next?"visible":"hidden");return next;})} aria-expanded={serverSidebarVisible} aria-controls="agora-server-sidebar">{serverSidebarVisible?"Masquer les salons":"Afficher les salons"}</button>}<button className="theme-toggle" type="button" onClick={() => setTheme(theme === "dark" ? "light" : "dark")} aria-label={theme === "dark" ? "Activer le thème clair" : "Activer le thème sombre"}>{theme === "dark" ? "☀︎ Thème clair" : "☾ Thème sombre"}</button><RealtimeNotifications token={token} onNavigate={next=>setPage(next)}/><button type="button" className="topbar-profile" onClick={()=>setPage("profile")} aria-label={`Ouvrir le profil de ${user.username}`}><span className="rail-avatar">{user.username.trim().slice(0,1).toUpperCase()}</span><span>{user.username}</span></button><button type="button" className="topbar-logout" onClick={logout} aria-label="Se déconnecter" title="Se déconnecter">↪</button></div></header>
      {joinQuestionnaire && <div className="join-questionnaire-backdrop" onMouseDown={event=>{if(event.target===event.currentTarget)setJoinQuestionnaire(null);}}><section className="join-questionnaire-dialog" role="dialog" aria-modal="true" aria-labelledby="join-questionnaire-title"><p className="eyebrow">DEMANDE D’ACCÈS</p><h2 id="join-questionnaire-title">Rejoindre {joinQuestionnaire.server.name}</h2><p>Le créateur demande quelques réponses avant d’examiner ta demande.</p>{joinQuestionnaire.questions.map((question,index)=><label className="join-question" key={index}><span>{index+1}. {question}</span><textarea value={joinQuestionnaire.answers[index] ?? ""} maxLength={1000} rows={3} onChange={event=>setJoinQuestionnaire(current=>current?({...current,answers:current.answers.map((answer,i)=>i===index?event.target.value:answer)}):current)} placeholder="Ta réponse…" /></label>)}<footer><button type="button" onClick={()=>setJoinQuestionnaire(null)}>Annuler</button><button type="button" disabled={joinQuestionnaire.answers.some(answer=>!answer.trim())} onClick={async()=>{const current=joinQuestionnaire;if(!current)return;try{await request(`/servers/${current.server.id}/join`,token,{method:"POST",body:JSON.stringify({answers:current.answers})});setJoinQuestionnaire(null);setNotice("Ta demande et tes réponses ont été envoyées aux responsables du serveur.");}catch(cause){setError(cause instanceof Error?cause.message:"Envoi de la demande impossible.");}}}>Envoyer ma demande</button></footer></section></div>}
      {error && <p className="form-error" role="alert">{error}</p>}
      {notice && <p className="success-note" role="status">{notice}</p>}
      {page === "directory" && <>
        <div className="intro"><p>DÉCOUVRIR</p><h1>{directorySubcategory || (directoryCategory || "L’annuaire")}</h1><label>Explore les communautés étudiantes et trouve ton espace.</label></div>
        <section className="directory-search"><input value={directoryQuery} onChange={e=>{setDirectoryQuery(e.target.value);const q=e.target.value.trim();window.history.replaceState({agora:true},"",q?`/search?q=${encodeURIComponent(q)}`:"/directory");}} placeholder="Rechercher un serveur, un créateur ou un tag…"/><button type="button" onClick={()=>{setDirectoryCategory("");setDirectorySubcategory("");setDirectoryQuery("");}}>Tout l’annuaire</button></section>
        <nav className="education-quick-filters" aria-label="Catégories d'enseignement">
          {[["Primaire","primaire"],["Collège","college"],["Lycée","lycee"],["Interlycées","interlycees"],["Études supérieures","etudes-superieures"]].map(([label,slug])=><button type="button" key={slug} className={directoryCategory===label?"active":""} onClick={()=>{setDirectoryCategory(label);setDirectorySubcategory("");}}>{label}</button>)}
        </nav>
        {(directoryCategory || directorySubcategory) && <button className="directory-back" onClick={()=>{setDirectoryCategory("");setDirectorySubcategory("");}}>← Toutes les catégories</button>}
        {!directoryCategory && <div className="grid">{categories.filter(category=>category.subcategories.length>0).map(category=><article key={category.slug}><div className="cathead"><h2>{category.name}</h2><small>{String(category.subcategories.length).padStart(2,"0")}</small></div><ul>{category.subcategories.map(item=><li key={item}><button className="category-link" onClick={()=>{setDirectoryCategory(category.name);setDirectorySubcategory(item);}}>{item} <span>↗</span></button></li>)}</ul></article>)}</div>}
        <h2 className="section-heading">Serveurs {directorySubcategory ? "dans cette matière" : "correspondants"}</h2>
        <div className="directory-server-grid">{directoryServers.map(server=><article className="directory-server-card" key={server.id}><div><small>{server.school_establishment ? server.school_establishment+" · " : ""}{server.category}{server.subcategory ? " · "+server.subcategory : ""} · {server.visibility==="request"?"Sur demande":"Ouvert"}</small><h3>{server.name}</h3><p>{server.description || "Aucune description."}</p></div><div className="directory-tags">{(server.tags ?? []).map(tag=><span key={tag}>#{tag}</span>)}</div><footer><span>Créé par {server.creator ?? "Membre AGORA"}</span><button onClick={()=>void openServer(server)}>Rejoindre ↗</button></footer></article>)}{directoryServers.length===0 && <p className="quiet">Aucun serveur ne correspond à ta recherche pour le moment.</p>}</div>
        <details className="server-create"><summary>Créer un serveur</summary><form onSubmit={createServer}><p className="server-visibility-help">Ton serveur sera automatiquement rattaché à l’établissement associé à ta vérification AGORA. Tu ne peux pas créer de serveur au nom d’un autre établissement.</p><input value={newServerName} onChange={e=>setNewServerName(e.target.value)} placeholder="Nom du serveur" required minLength={2} maxLength={80}/><input value={newServerDescription} onChange={e=>setNewServerDescription(e.target.value)} placeholder="Description" maxLength={1000}/><label>Accès au serveur</label><select value={newServerVisibility} onChange={e=>setNewServerVisibility(e.target.value as "public"|"request")}><option value="public">Ouvert — rejoindre directement</option><option value="request">Sur demande — validation nécessaire</option></select><small className="server-visibility-help">En mode « Sur demande », les responsables doivent accepter chaque nouvel arrivant.</small>{newServerVisibility === "request" && <><label>Questions du formulaire d’accès (une par ligne, 8 maximum)</label><textarea className="server-join-questions-input" value={newServerQuestions} onChange={e=>setNewServerQuestions(e.target.value)} placeholder={"Pourquoi souhaites-tu rejoindre ce serveur ?\nQuel est ton niveau / ta classe ?"} rows={4} maxLength={2400}/><small>Les candidats devront répondre à chaque question. Seuls les responsables du serveur verront leurs réponses.</small></>}<label>Catégorie</label><select value={newServerCategory} onChange={e=>{setNewServerCategory(e.target.value);const found=categories.find(item=>item.name===e.target.value);setNewServerSubcategory(found?.subcategories[0]??"");}}>{categories.map(item=><option key={item.slug} value={item.name}>{item.name}</option>)}</select><label>Matière / formation</label><select value={newServerSubcategory} onChange={e=>setNewServerSubcategory(e.target.value)}>{(categories.find(item=>item.name===newServerCategory)?.subcategories ?? []).map(item=><option key={item} value={item}>{item}</option>)}</select><label>Tags (virgules, 10 maximum)</label><input value={newServerTags} onChange={e=>setNewServerTags(e.target.value)} placeholder="révisions, brevet, entraide"/><button type="submit">Créer mon serveur</button></form></details>
      </>}      {page === "servers" && <>
        <div className="intro"><p>VOTRE ESPACE</p><h1>Mes serveurs</h1><label>Retrouve les discussions de tes communautés.</label></div>
        <div className="server-workspace">
          <aside className="server-list" id="agora-server-sidebar">
            <div className="server-icon-rail">
            <div className="server-list-heading"><span>ESPACES</span><button type="button" title="Découvrir les serveurs" onClick={()=>setPage("directory")}>⌕</button></div>
            <div className="channel-server-picker"><small>MES SERVEURS</small>{servers.map((server) => <button className={selectedServer === server.id ? "selected" : ""} key={server.id} title={server.name} onClick={() => void openServer(server)}><span className="server-guild-avatar">{server.name.trim().slice(0, 2).toUpperCase()}</span><span className="server-guild-name">{server.name}</span></button>)}</div>

            </div>
            <div className="channel-sidebar">
            {selectedServer&&<>
              <div className="channel-server-title"><div className="channel-server-identity"><span className="channel-server-kicker">ESPACE ACTIF</span><strong>{servers.find(item=>item.id===selectedServer)?.name ?? "Serveur"}</strong></div><div className="channel-server-actions"><button type="button" className="channel-server-manage" title="Paramètres du serveur" onClick={()=>{setServerSettingsOpen(true);window.history.pushState({agora:true},"",`/servers/${selectedServer}/settings`);}}>⚙ <span>Gérer</span></button><button type="button" className="channel-server-add" title="Créer un salon" onClick={()=>document.getElementById("channel-create-name")?.focus()}>＋</button></div></div>
              {serverChannelCategories.map(category=><div className="server-channel-category" key={category.id}>
                <button type="button" className="channel-group-title" aria-expanded={!collapsedChannelCategories.includes(category.id)} onClick={()=>setCollapsedChannelCategories(current=>current.includes(category.id)?current.filter(id=>id!==category.id):[...current,category.id])}>{category.name.toUpperCase()} <span>{collapsedChannelCategories.includes(category.id)?"›":"⌄"}</span></button>
                {!collapsedChannelCategories.includes(category.id)&&channels.filter(channel=>serverChannelMeta.find(meta=>meta.id===channel.id)?.category_id===category.id).map(channel=><button title={serverChannelMeta.find(meta=>meta.id===channel.id)?.topic||channel.name} className={selectedChannel===channel.id?"selected":""} key={channel.id} onClick={()=>{setSelectedChannel(channel.id);if(channel.type==="text")window.history.pushState({agora:true},"",`/servers/${selectedServer}/channels/${channel.id}`);}}><span className="channel-kind">{channel.type==="voice"?"◖":"#"}</span>{channel.name}</button>)}
              </div>)}
              {channels.filter(channel=>!serverChannelMeta.find(meta=>meta.id===channel.id)?.category_id).length>0&&<div className="server-channel-category">
                <button type="button" className="channel-group-title" aria-expanded={!collapsedChannelCategories.includes("__uncategorized__")} onClick={()=>setCollapsedChannelCategories(current=>current.includes("__uncategorized__")?current.filter(id=>id!=="__uncategorized__"):[...current,"__uncategorized__"])}>SALONS <span>{collapsedChannelCategories.includes("__uncategorized__")?"›":"⌄"}</span></button>
                {!collapsedChannelCategories.includes("__uncategorized__")&&channels.filter(channel=>!serverChannelMeta.find(meta=>meta.id===channel.id)?.category_id).map(channel=><button title={serverChannelMeta.find(meta=>meta.id===channel.id)?.topic||channel.name} className={selectedChannel===channel.id?"selected":""} key={channel.id} onClick={()=>{setSelectedChannel(channel.id);if(channel.type==="text")window.history.pushState({agora:true},"",`/servers/${selectedServer}/channels/${channel.id}`);}}><span className="channel-kind">{channel.type==="voice"?"◖":"#"}</span>{channel.name}</button>)}
              </div>}
              <form className="channel-create-form" onSubmit={async event=>{event.preventDefault();try{await request(`/servers/${selectedServer}/channels`,token,{method:"POST",body:JSON.stringify({name:newChannelName,channel_type:newChannelType})});setNewChannelName("");setChannels(await request<Channel[]>(`/servers/${selectedServer}/channels`,token));}catch(cause){setError(cause instanceof Error?cause.message:"Création du salon impossible.");}}}><input id="channel-create-name" value={newChannelName} onChange={e=>setNewChannelName(e.target.value)} placeholder="Créer un salon…" minLength={2} maxLength={80} required/><select aria-label="Type de salon" value={newChannelType} onChange={e=>setNewChannelType(e.target.value as "text"|"voice")}><option value="text">Texte</option><option value="voice">Vocal</option></select><button type="submit" title="Ajouter">＋</button></form>
            </>}
            {!selectedServer&&<div className="channel-sidebar-empty"><div className="channel-sidebar-empty-mark">A</div><span className="channel-sidebar-empty-kicker">BIENVENUE</span><h2>Ton espace</h2><p>Choisis un serveur dans la barre de gauche pour retrouver ses salons et ses discussions.</p><button type="button" onClick={()=>setPage("directory")}>Découvrir les serveurs <span>↗</span></button><div className="channel-sidebar-empty-tip"><span>✦</span> Les communautés qui te ressemblent t’attendent sur AGORA.</div></div>}
            </div>
            <div className="guild-user-panel">
              <button type="button" className="guild-user-profile" onClick={()=>setPage("profile")} title="Ouvrir mon profil">
                <span className="guild-user-avatar">{user.username.trim().slice(0,1).toUpperCase()}</span>
                <span className="guild-user-identity"><strong>{user.username}</strong><small>Connecté</small></span>
              </button>
              <button type="button" className="guild-user-settings" onClick={()=>setPage("settings")} title="Paramètres">⚙</button>
              <button type="button" className="guild-user-logout" onClick={logout} title="Se déconnecter">↪</button>
            </div>
          </aside>
          <section className={`chat-panel server-detail-page${serverSettingsOpen ? " server-settings-page-open" : ""}`}>
            {selectedServer ? (serverSettingsOpen ? <div className="server-settings-page"><button type="button" className="page-back" onClick={()=>{setServerSettingsOpen(false);window.history.pushState({agora:true},"",`/servers/${selectedServer}${selectedChannel?`/channels/${selectedChannel}`:""}`);}}>← Retour au serveur</button><ServerFeatures token={token} serverId={selectedServer}/><ServerBoostControls token={token} serverId={selectedServer}/></div> : <>
              {channels.find(item=>item.id===selectedChannel)?.type==="voice" ? <div className="voice-channel-placeholder"><span className="voice-channel-icon">◖</span><h2>{channels.find(item=>item.id===selectedChannel)?.name}</h2><p>Salon vocal AGORA. La connexion audio est disponible lorsque tu rejoins le salon.</p><VoiceRoomControl token={token} roomId={selectedChannel}/></div> : <>
              <div className="channel-heading"><div className="channel-title-group"><span className="channel-heading-hash">#</span><strong>{channels.find(item=>item.id===selectedChannel)?.name ?? "Choisis un salon"}</strong><small>{serverChannelMeta.find(meta=>meta.id===selectedChannel)?.topic||"Les discussions de la communauté"}</small></div><div className="channel-toolbar"><button type="button" title="Épingles" onClick={()=>void loadPins()}>⌑</button><button type="button" title={membersVisible?"Masquer les membres":"Afficher les membres"} onClick={()=>setMembersVisible(value=>!value)}>☷</button><button type="button" title="Rechercher" onClick={()=>setMessageSearchOpen(value=>!value)}>⌕</button></div></div>
               {messageSearchOpen&&<div className="message-search-panel"><input value={messageSearch} onChange={e=>setMessageSearch(e.target.value)} onKeyDown={e=>{if(e.key==="Enter")void searchMessages();}} placeholder="Rechercher dans ce serveur…"/><button type="button" onClick={()=>void searchMessages()}>Rechercher</button>{messageSearchResults.map(item=><button type="button" className="message-search-result" key={item.id} onClick={()=>document.getElementById(`message-${item.id}`)?.scrollIntoView({behavior:"smooth",block:"center"})}>{item.content.slice(0,180)} ↗</button>)}</div>}
               {pinnedMessageIds.length>0&&<div className="pinned-message-strip"><strong>Messages épinglés</strong>{pinnedMessageIds.map(item=><button type="button" key={item.message_id} onClick={()=>document.getElementById(`message-${item.message_id}`)?.scrollIntoView({behavior:"smooth",block:"center"})} title="Retrouver le message">{item.content.slice(0,72)||"Pièce jointe"} ↗</button>)}</div>}
              <div className="message-list">{messages.map((message,index) => {
                const previous=messages[index-1];
                const grouped=previous?.author_id===message.author_id && new Date(message.created_at).getTime()-new Date(previous.created_at).getTime()<5*60*1000;
                return <article id={`message-${message.id}`} className={grouped?"message-grouped":""} key={message.id} onContextMenu={event=>{event.preventDefault();setMessageContextMenu({message,x:Math.min(event.clientX,window.innerWidth-225),y:Math.min(event.clientY,window.innerHeight-245)});}}>
                  {!grouped&&<div className="message-avatar">{message.author_id===user.id?user.username.slice(0,1).toUpperCase():"M"}</div>}
                  <div className="message-body"><div className="message-meta">{!grouped&&<strong>{message.author_id === user.id ? user.username : (message.author_username ?? "Membre")}</strong>}<small>{new Date(message.created_at).toLocaleString("fr-FR",{hour:"2-digit",minute:"2-digit",day:"2-digit",month:"short"})}</small></div>
                  {message.reply_to&&<blockquote className="message-reply-quote">{message.reply_to.content}</blockquote>}<p>{renderServerEmojiText(message.content)}</p>
                   {(reactionCounts[message.id]?.length??0)>0&&<div className="message-reaction-counts">{reactionCounts[message.id].map(item=><span key={item.emoji}>{item.emoji} {item.count}</span>)}</div>}
                  {message.attachments?.map(a=><ChatAttachmentView key={a.id} token={token} attachment={a} onError={setError}/>)}
                  {message.author_id !== user.id && <button className="report-link" onClick={() => setReportMessage(message.id)}>Signaler</button>}</div>
                  <div className="message-hover-actions"><button type="button" title="Choisir une réaction" aria-expanded={reactionPickerFor===message.id} onClick={()=>setReactionPickerFor(current=>current===message.id?null:message.id)}>☺</button>{reactionPickerFor===message.id&&<span className="message-reaction-picker" role="group" aria-label="Choisir une réaction">{["👍","❤️","😂","🎉","😮","👏"].map(emoji=><button type="button" key={emoji} aria-label={`Réagir ${emoji}`} onClick={()=>{void reactToMessage(message.id,emoji);setReactionPickerFor(null);}}>{emoji}</button>)}</span>}<button type="button" title="Répondre" onClick={()=>setReplyTarget(message)}>↩</button><button type="button" title="Ouvrir le fil" onClick={()=>setThreadTarget(message)}>☷ {messages.filter(item=>item.reply_to?.id===message.id).length||""}</button><button type="button" title="Épingler" onClick={()=>void pinMessage(message.id)}>⌑</button><button type="button" title="Plus d’options" onClick={event=>{const rect=event.currentTarget.getBoundingClientRect();setMessageContextMenu({message,x:Math.min(rect.right-210,window.innerWidth-225),y:Math.min(rect.bottom,window.innerHeight-245)});}}>⋯</button></div>
                </article>;
              })}</div>
              {threadTarget&&<section className="thread-panel" aria-label="Fil de discussion">
                <header><div><span>DISCUSSION</span><strong>Fil de réponses</strong><small>Message de départ : {threadTarget.content.slice(0,110)}</small></div><button type="button" onClick={()=>setThreadTarget(null)} aria-label="Fermer le fil">×</button></header>
                <div className="thread-replies">{messages.filter(item=>item.reply_to?.id===threadTarget.id).map(item=><article key={item.id}><strong>{item.author_id===user.id?user.username:(item.author_username ?? "Membre")}</strong><small>{new Date(item.created_at).toLocaleString("fr-FR",{hour:"2-digit",minute:"2-digit"})}</small><p>{item.content}</p></article>)}{messages.filter(item=>item.reply_to?.id===threadTarget.id).length===0&&<p className="thread-empty">Aucune réponse pour le moment. Lance la discussion !</p>}</div>
                <button type="button" className="thread-reply-button" onClick={()=>setReplyTarget(threadTarget)}>↩ Répondre dans ce fil</button>
              </section>}
              {messageContextMenu&&<div className="message-context-menu" style={{left:messageContextMenu.x,top:messageContextMenu.y}} role="menu" onPointerDown={event=>event.stopPropagation()}>
                <button type="button" role="menuitem" onClick={()=>{setReplyTarget(messageContextMenu.message);setMessageContextMenu(null);}}>↩ Répondre</button>
                <button type="button" role="menuitem" onClick={()=>{void pinMessage(messageContextMenu.message.id);setMessageContextMenu(null);}}>⌑ Épingler le message</button>
                <button type="button" role="menuitem" onClick={()=>{setForwardMessage(messageContextMenu.message);setForwardChannelId(selectedChannel);setMessageContextMenu(null);}}>➦ Transférer</button>
                <button type="button" role="menuitem" onClick={()=>{void navigator.clipboard?.writeText(messageContextMenu.message.content);setMessageContextMenu(null);setNotice("Message copié.");}}>▢ Copier le texte</button>
                <button type="button" role="menuitem" onClick={()=>void copyMessageLink(messageContextMenu.message.id)}>🔗 Copier le lien du message</button>
                <button className="danger" type="button" role="menuitem" onClick={()=>void deleteMessage(messageContextMenu.message)}>⌫ Supprimer le message</button>
              </div>}
              {forwardMessage&&<div className="message-forward-backdrop" onMouseDown={event=>{if(event.target===event.currentTarget)setForwardMessage(null);}}><section className="message-forward-dialog" role="dialog" aria-modal="true" aria-labelledby="forward-title"><h3 id="forward-title">Transférer le message</h3><p>{forwardMessage.content.slice(0,180)}</p><label>Salon de destination</label><select value={forwardChannelId} onChange={event=>setForwardChannelId(event.target.value)}>{channels.filter(channel=>channel.type==="text").map(channel=><option key={channel.id} value={channel.id}># {channel.name}</option>)}</select><div><button type="button" onClick={()=>setForwardMessage(null)}>Annuler</button><button type="button" disabled={!forwardChannelId} onClick={()=>void forwardMessageToChannel()}>Transférer</button></div></section></div>}
              <form className="message-composer" onSubmit={sendMessage}>{replyTarget&&<div className="reply-preview">Réponse à : {replyTarget.content.slice(0,90)} <button type="button" onClick={()=>setReplyTarget(null)}>×</button></div>}{messageFile&&<div className="message-file-preview">📎 {messageFile.name}<button type="button" onClick={()=>setMessageFile(null)} aria-label="Retirer la pièce jointe">×</button></div>}<button type="button" className="composer-add" title="Joindre un fichier" onClick={()=>document.getElementById("server-message-file")?.click()}>＋</button>{serverEmojis.length>0&&<span className="composer-emoji-wrap"><button type="button" className="composer-add" title="Émojis du serveur" aria-expanded={composerEmojiOpen} onClick={()=>setComposerEmojiOpen(value=>!value)}>☺</button>{composerEmojiOpen&&<span className="message-reaction-picker" role="group" aria-label="Émojis du serveur">{serverEmojis.map(item=><button type="button" key={item.id} title={`:${item.name}:`} onClick={()=>{setMessageText(value=>value+` :${item.name}:`);setComposerEmojiOpen(false);}}><img src={`${API}${item.url}`} alt={item.name} width={22} height={22}/></button>)}</span>}</span>}{Capacitor.isNativePlatform() && <button type="button" className="composer-add" title="Prendre une photo" onClick={() => void captureNativePhoto().then(setMessageFile).catch(cause => setError(cause instanceof Error ? cause.message : "Ouverture de la caméra impossible."))}>📷</button>}<input value={messageText} onChange={(e) => setMessageText(e.target.value)} placeholder={`Envoyer un message dans #${channels.find(item=>item.id===selectedChannel)?.name??"salon"}`} maxLength={10000} /><input id="server-message-file" className="composer-file" type="file" aria-label="Joindre un fichier" onChange={e=>setMessageFile(e.target.files?.[0]??null)}/><button type="submit" title="Envoyer">➤</button></form>
              <button type="button" className="server-settings-entry" onClick={()=>{setServerSettingsOpen(true);window.history.pushState({agora:true},"",`/servers/${selectedServer}/settings`);}}><span className="server-settings-entry-icon">⚙</span><span><strong>Paramètres du serveur</strong><small>Rôles, membres, salons et permissions</small></span><span className="server-settings-entry-arrow">›</span></button>
              </>}
            </>) : <div className="server-home">
                <div className="server-home-topline"><span className="server-home-kicker">TON ESPACE AGORA</span><span className="server-home-online">Espace communautaire</span></div>
                <section className="server-home-hero">
                  <div className="server-home-hero-copy"><span className="server-home-pill">BIENVENUE SUR AGORA</span><h1>Salut {user.username} 👋</h1><p>Retrouve tes communautés, échange avec les autres et avance ensemble.</p><div className="server-home-actions"><button type="button" onClick={()=>setPage("directory")}>⌕ Explorer les communautés</button><button type="button" className="server-home-secondary" onClick={()=>setPage("messages")}>▤ Ouvrir mes messages</button></div></div>
                  <div className="server-home-hero-art" aria-hidden="true"><div className="server-home-orbit server-home-orbit-one"/><div className="server-home-orbit server-home-orbit-two"/><div className="server-home-art-core">A</div><span className="server-home-art-star">✦</span><span className="server-home-art-dot"/></div>
                </section>
                <div className="server-home-section-head"><div><span>REPRENDRE</span><h2>Mes serveurs</h2><p>Accède directement à tes espaces habituels.</p></div><button type="button" onClick={()=>setPage("directory")}>Tout découvrir <span>↗</span></button></div>
                {servers.length>0?<div className="server-home-grid">{servers.slice(0,6).map(server=><button type="button" className="server-home-card" key={server.id} onClick={()=>void openServer(server)}><span className="server-home-card-icon">{server.name.trim().slice(0,2).toUpperCase()}</span><span className="server-home-card-copy"><strong>{server.name}</strong><small>{server.category||"Communauté"}{server.subcategory?" · "+server.subcategory:""}</small></span><span className="server-home-card-arrow">↗</span></button>)}</div>:<div className="server-home-empty"><span>▦</span><div><strong>Ton premier espace t’attend</strong><p>Rejoins une communauté ou crée un serveur pour commencer à échanger.</p></div><button type="button" onClick={()=>setPage("directory")}>Découvrir les serveurs</button></div>}
                <div className="server-home-bottom-grid">
                  <button type="button" className="server-home-shortcut" onClick={()=>setPage("friends")}><span className="server-home-shortcut-icon">♧</span><span><strong>Retrouver mes amis</strong><small>Voir les personnes avec qui tu échanges</small></span><b>→</b></button>
                  <button type="button" className="server-home-shortcut" onClick={()=>setPage("suggestions")}><span className="server-home-shortcut-icon">✧</span><span><strong>Faire évoluer AGORA</strong><small>Partager une idée ou proposer une amélioration</small></span><b>→</b></button><button type="button" className="server-home-shortcut" onClick={()=>setPage("myreports")}><span className="server-home-shortcut-icon">⚑</span><span><strong>Mes signalements</strong><small>Suivre les demandes transmises à la modération</small></span><b>→</b></button>
                </div>
              </div>}
          </section>
          {membersVisible&&selectedServer&&!serverSettingsOpen&&<aside className="member-sidebar"><div className="member-sidebar-heading">MEMBRES — {serverMembers.length}</div>{["owner","admin","moderator","member","guest"].map(role=>{const group=serverMembers.filter(member=>member.role===role);return group.length>0?<section className="member-role-group" key={role}><h3>{role==="owner"?"PROPRIÉTAIRE":role==="admin"?"ADMINISTRATEURS":role==="moderator"?"MODÉRATEURS":role==="guest"?"INVITÉS":"MEMBRES"} — {group.length}</h3>{group.map(member=><button type="button" className="member-row member-profile-button" key={member.id} onClick={()=>window.location.assign(`/u/${encodeURIComponent(member.handle)}`)}><span className="member-avatar">{member.username.slice(0,1).toUpperCase()}</span><span className="member-profile-copy"><strong>{member.username}</strong><small>@{member.handle}</small>{member.role_badges?.length?<span className="member-role-badges">{member.role_badges.filter(badge=>["founder","admin","moderator","teacher","cpe","school_admin","school_staff","parent","student"].includes(badge)).map(badge=><i className={`member-role-badge role-${badge}`} key={badge}>{badge==="founder"?"♛ Fondateur":badge==="admin"?"⚙ Admin":badge==="moderator"?"⚑ Modo":badge==="teacher"?"✎ Professeur":badge==="cpe"?"♧ CPE":badge==="school_admin"?"▣ Direction":badge==="school_staff"?"▤ Personnel":badge==="parent"?"⌂ Parent":"Élève"}</i>)}</span>:null}</span></button>)}</section>:null;})}</aside>}
        </div>
      </>}
      {page === "features" && <FeatureCenter token={token} roles={user.platform_roles}/> }
      {page === "donate" && <DonationPage/>}
      {page === "school" && <WorkspaceHub token={token}/> }
      {page === "appeal" && <AppealCenter token={token}/> }
      {page === "myreports" && <MyReports token={token}/> }
      {page === "developers" && <DevelopersPage />}
      {page === "staff" && user.platform_roles.some((role) => ["moderator", "admin", "founder"].includes(role)) && <StaffPanel token={token} roles={user.platform_roles} username={user.username}/>}
      {page === "moderation" && user.platform_roles.some((role) => ["moderator", "admin", "founder"].includes(role)) && <ModerationQueue token={token}/>}
      {page === "profile" && <ProfileFriends token={token} user={user} mode="profile"/>}
      {page === "friends" && <ProfileFriends token={token} user={user} mode="friends" onOpenConversation={(id)=>openConversation(id,"friends")}/>}
      {page === "messages" && <ProfileFriends token={token} user={user} mode="messages" onOpenConversation={(id)=>openConversation(id,"messages")}/>}
      {page === "settings" && <>
        <div className="intro"><p>PERSONNALISATION</p><h1>Paramètres</h1><label>Gère l’apparence et la sécurité de ton compte AGORA.</label></div>
        <section className="settings-grid">
          <article className="feature-panel"><h2>Apparence générale</h2><p>Choisis ton thème AGORA. La palette de couleurs officielle reste inchangée.</p>
            <div className="settings-theme-actions"><button type="button" className={theme==="dark"?"selected":""} onClick={()=>setTheme("dark")}>☾ Thème sombre</button><button type="button" className={theme==="light"?"selected":""} onClick={()=>setTheme("light")}>☀︎ Thème clair</button></div>
          </article>
          <article className="feature-panel"><h2>Identité du profil</h2><p>Modifie ton nom affiché, ta présentation et les éléments de ton profil.</p><button type="button" onClick={()=>setPage("profile")}>Modifier mon profil</button></article>
        </section>
        <BackgroundStudio/>
        <AccountSecurity token={token}/>
      </>}
      {page === "support" && user.platform_roles.some((role) => ["moderator", "admin", "founder"].includes(role)) && <SupportInbox token={token} />}
      {page === "verification" && user.platform_roles.some((role) => ["admin", "founder"].includes(role)) && <VerificationQueue token={token} />}
      {page === "suggestions" && <>
        <div className="intro"><p>FAIRE ÉVOLUER AGORA</p><h1>Suggestions</h1><label>Propose une matière, une fonctionnalité ou une amélioration.</label></div>
        <form className="suggestion-form" onSubmit={createSuggestion}>
          <input value={suggestionTitle} onChange={(e) => setSuggestionTitle(e.target.value)} placeholder="Titre de la suggestion" required minLength={4} maxLength={120} />
          <select value={suggestionCategory} onChange={(e) => setSuggestionCategory(e.target.value)}>
            <option value="subject">Ajouter une matière</option><option value="feature">Nouvelle fonctionnalité</option>
            <option value="improvement">Amélioration</option><option value="design">Interface / design</option>
            <option value="bug">Signaler un bug</option><option value="other">Autre</option>
          </select>
          <textarea value={suggestionDescription} onChange={(e) => setSuggestionDescription(e.target.value)} placeholder="Décris ta proposition…" required minLength={10} maxLength={4000} />
          <button type="submit">Envoyer la suggestion</button>
        </form>
        <div className="suggestion-list">{suggestions.map((item) => <article key={item.id}>
          <div><small>{item.category} · {item.status}</small><h2>{item.title}</h2><p>{item.description}</p>
          {item.staff_response && <p className="muted">Réponse AGORA : {item.staff_response}</p>}</div>
          <button onClick={() => void voteSuggestion(item.id)}>▲ {item.votes}</button>
          {user.platform_roles.some((role) => ["moderator", "admin", "founder"].includes(role)) && <div className="suggestion-admin">
            <label>Statut</label>
            <select value={suggestionStatuses[item.id] ?? item.status} onChange={(e) => setSuggestionStatuses((current) => ({ ...current, [item.id]: e.target.value }))}>
              <option value="received">Reçue</option><option value="reviewing">En étude</option><option value="accepted">Acceptée</option>
              <option value="in_development">En développement</option><option value="completed">Terminée</option><option value="rejected">Refusée</option>
            </select>
            <textarea value={suggestionResponses[item.id] ?? item.staff_response} onChange={(e) => setSuggestionResponses((current) => ({ ...current, [item.id]: e.target.value }))} placeholder="Réponse de l'équipe…" maxLength={2000}/>
            <button onClick={() => void updateSuggestion(item.id, item.status, item.staff_response)}>Mettre à jour</button>
          </div>}
        </article>)}</div>
      </>}
      <footer><span>AGORA — Un lycée. Une communauté.</span><span>AGORA n'est pas affiliée à la Croix-Rouge de Brest et ne représente pas cet organisme.</span></footer>
    </section>
    {reportMessage && <ReportMessageDialog messageId={reportMessage} token={token} onClose={() => setReportMessage(null)} onSubmitted={() => { setReportMessage(null); setNotice("Signalement transmis."); }} />}
  </main>;
}
