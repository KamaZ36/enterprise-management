import type { PublicLocation } from "~/utils/locations";

export function useLocations() {
  const api = usePublicApi();
  const locations = useState<PublicLocation[]>("landing-locations", () => []);
  const pending = useState<boolean>("landing-locations-pending", () => false);
  const loaded = useState<boolean>("landing-locations-loaded", () => false);

  async function load(): Promise<void> {
    if (loaded.value || pending.value) {
      return;
    }

    pending.value = true;

    try {
      const data = await api<PublicLocation[]>("/api/business/locations");
      locations.value = Array.isArray(data) ? data : [];
    } catch {
      locations.value = [];
    } finally {
      loaded.value = true;
      pending.value = false;
    }
  }

  onMounted(() => {
    void load();
  });

  return { locations, pending, loaded, reload: load };
}
