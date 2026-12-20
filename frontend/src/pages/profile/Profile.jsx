import { useEffect, useState } from "react";
import PageLayout from "../../components/general/PageLayout";
import Title from "../../components/general/Title";
import AxiosInstance from "../../api/api";
import { API_URLS } from "../../config/urls";
import userimage from "../../assets/userimage.png";

function ProfileImage() {
  return (
    <img
      src={userimage}
      alt="Profile Image Placeholder"
      className="h-40 w-40 rounded-full object-cover mx-auto mt-8 mb-2 ring-4 ring-[#0b3c41]/20 shadow-md"
    />
  );
}

function ProfileDetails({ username, role, email }) {
  return (
    <div className="px-6 pb-8 pt-2 text-center space-y-1">
      <div className="text-2xl font-semibold text-[#0b3c41]">{username}</div>
      <div className="capitalize text-sm font-medium text-gray-500 tracking-wide">
        {role}
      </div>
      <div className="text-base text-gray-700 break-all">{email}</div>
    </div>
  );
}

function ProfileContainer({ details }) {
  return (
    <div className="bg-white border-2 border-[#0b3c41] rounded-2xl shadow-lg w-full max-w-sm mx-auto overflow-hidden">
      <ProfileImage />
      <ProfileDetails
        username={details.username}
        role={details.role}
        email={details.email}
      />
    </div>
  );
}

function Profile() {
  const [details, setDetails] = useState({
    username: "",
    role: "",
    email: "",
  });

  useEffect(() => {
    async function fetchProfileDetails() {
      try {
        const response = await AxiosInstance.get(API_URLS.PROFILE);
        setDetails({
          username: response.data.name,
          role: response.data.role,
          email: response.data.email,
        });
      } catch (err) {
        console.error(err.message);
      }
    }

    fetchProfileDetails();
  }, []);

  return (
    <PageLayout current="Profile">
      <main id="main-content">
        <Title message="Profile" />
        <ProfileContainer details={details} />
      </main>
    </PageLayout>
  );
}

export default Profile;
